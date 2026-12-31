using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>Step 5: yield to the player in narrow passages (sor.ai.laisserpasser).</summary>
public static partial class OfflineAI
{
	// ----- Step 5: yield to the player in narrow passages (sor.ai.laisserpasser) -----

	private static readonly Dictionary<int, float> yieldNextCheck = new Dictionary<int, float>();
	// Last decision per NPC, for the diagnostic trace only (hold <-> near state change); it is not a decision cache.
	private static readonly Dictionary<int, bool> yieldPrevBlocked = new Dictionary<int, bool>();
	// Step 5 v5 (per-NPC cap): start time of the current hold and end time of the give-up reprieve.
	private static readonly Dictionary<int, float> yieldHoldStart = new Dictionary<int, float>();
	private static readonly Dictionary<int, float> yieldGiveUpUntil = new Dictionary<int, float>();
	// Scratch buffers for targeted eviction (used only when a map grows past YieldDictionaryLimit).
	private static readonly List<int> yieldEvictIds = new List<int>(64);
	private static readonly HashSet<int> yieldLiveIds = new HashSet<int>();
	// Values of the last check, for the diagnostic trace only (single-threaded main loop).
	private static float yieldLastDist = 99f;
	private static float yieldLastDot;
	private static float yieldLastDestX;
	private static float yieldLastDestY;
	private static bool yieldLastMoving;

	/// <summary>
	/// Targeted eviction when a per-NPC yield map grows past YieldDictionaryLimit. Expired trace deadlines,
	/// expired reprieves, holds of NPCs no longer in the agent list and stale trace-only entries go first.
	/// A live NPC's hold timer and every active give-up reprieve are kept: the old full Clear() restarted
	/// active holds (fresh 4.5 s cap) and dropped active reprieves.
	/// </summary>
	private static void YieldEvictTargeted(int currentId)
	{
		float now = Time.time;
		if (yieldNextCheck.Count > YieldDictionaryLimit)
		{
			yieldEvictIds.Clear();
			foreach (KeyValuePair<int, float> kv in yieldNextCheck)
			{
				if (now >= kv.Value)
				{
					yieldEvictIds.Add(kv.Key);
				}
			}
			for (int i = 0; i < yieldEvictIds.Count; i++)
			{
				yieldNextCheck.Remove(yieldEvictIds[i]);
			}
		}
		if (yieldGiveUpUntil.Count > YieldDictionaryLimit)
		{
			yieldEvictIds.Clear();
			foreach (KeyValuePair<int, float> kv in yieldGiveUpUntil)
			{
				if (now >= kv.Value)
				{
					yieldEvictIds.Add(kv.Key);
				}
			}
			for (int i = 0; i < yieldEvictIds.Count; i++)
			{
				yieldGiveUpUntil.Remove(yieldEvictIds[i]);
			}
		}
		if (yieldHoldStart.Count > YieldDictionaryLimit)
		{
			GameController gc = GameController.gameController;
			if (gc != null && gc.agentList != null)
			{
				yieldLiveIds.Clear();
				for (int i = 0; i < gc.agentList.Count; i++)
				{
					Agent live = gc.agentList[i];
					if (live != null)
					{
						yieldLiveIds.Add(live.GetInstanceID());
					}
				}
				yieldEvictIds.Clear();
				foreach (int id in yieldHoldStart.Keys)
				{
					if (id != currentId && !yieldLiveIds.Contains(id))
					{
						yieldEvictIds.Add(id);
					}
				}
				for (int i = 0; i < yieldEvictIds.Count; i++)
				{
					yieldHoldStart.Remove(yieldEvictIds[i]);
				}
			}
		}
		if (yieldPrevBlocked.Count > YieldDictionaryLimit)
		{
			yieldEvictIds.Clear();
			foreach (int id in yieldPrevBlocked.Keys)
			{
				if (!yieldHoldStart.ContainsKey(id) && !yieldGiveUpUntil.ContainsKey(id))
				{
					yieldEvictIds.Add(id);
				}
			}
			for (int i = 0; i < yieldEvictIds.Count; i++)
			{
				yieldPrevBlocked.Remove(yieldEvictIds[i]);
			}
		}
	}

	/// <summary>
	/// True when the player stands in front of this moving NPC's path and blocks it.
	/// Step 5 v3 (23 dec. 2026, attempt 2): evaluated on every call (no 0.1 s decision cache) because
	/// the pathing window in front of the player is short (~40 ms in the level 7 chase); a move NPC
	/// yields at contact (d <= 0.8) or when its move direction points at the player (d <= 1.1,
	/// dot >= 0.35). An inactive NPC (no path, no velocity) is never frozen and never counts as a hold.
	/// Step 5 v5 (28 dec. 2026): per-NPC hold cap with give-up and reprieve. After YieldMaxHoldSeconds
	/// of continuous hold the NPC gives up (returns false; trace [OfflineLaisserPasser] giveup) and is
	/// exempt from the rule for YieldGiveUpReprieveSeconds, so it resumes its path; after the reprieve
	/// it yields normally again. An unblocked NPC gets a fresh cap for its next hold.
	/// </summary>
	public static bool LaisserPasserBlocked(Agent agent)
	{
		if (agent == null || agent.isPlayer != 0)
		{
			return false;
		}
		// OFF: vanilla answer (false) and no check at all unless the diagnostic trace is on.
		bool on = yieldToPlayer;
		if (!on && !TraceTemoignage)
		{
			return false;
		}
		int id = agent.GetInstanceID();
		if (yieldPrevBlocked.Count > YieldDictionaryLimit || yieldNextCheck.Count > YieldDictionaryLimit
			|| yieldHoldStart.Count > YieldDictionaryLimit || yieldGiveUpUntil.Count > YieldDictionaryLimit)
		{
			YieldEvictTargeted(id);
		}
		bool reprieve = false;
		float giveUpUntil;
		if (yieldGiveUpUntil.TryGetValue(id, out giveUpUntil))
		{
			if (Time.time < giveUpUntil)
			{
				reprieve = true;
			}
			else
			{
				yieldGiveUpUntil.Remove(id);
			}
		}
		bool blocked = LaisserPasserCheck(agent);
		if (on && reprieve)
		{
			// Give-up reprieve: the NPC is not frozen and can walk past the player.
			blocked = false;
			yieldHoldStart.Remove(id);
		}
		else if (on && blocked)
		{
			float holdStart;
			if (!yieldHoldStart.TryGetValue(id, out holdStart))
			{
				yieldHoldStart[id] = Time.time;
			}
			else if (Time.time - holdStart >= YieldMaxHoldSeconds)
			{
				float held = Time.time - holdStart;
				yieldHoldStart.Remove(id);
				yieldGiveUpUntil[id] = Time.time + YieldGiveUpReprieveSeconds;
				blocked = false;
				if (TraceTemoignage)
				{
					Debug.Log("[OfflineLaisserPasser] giveup t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + id + " held=" + held.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " d=" + yieldLastDist.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " pos=" + agent.tr.position.x.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," + agent.tr.position.y.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " goal=" + agent.mostRecentGoalCode + " reprieve=" + YieldGiveUpReprieveSeconds.ToString("0.#", System.Globalization.CultureInfo.InvariantCulture));
				}
			}
		}
		else
		{
			yieldHoldStart.Remove(id);
		}
		bool prevBlocked;
		bool known = yieldPrevBlocked.TryGetValue(id, out prevBlocked);
		yieldPrevBlocked[id] = blocked;
		if (TraceTemoignage)
		{
			// trace only (0.1 s per NPC + every hold/near state change): the decision itself is not cached
			bool changed = !known || prevBlocked != blocked;
			if ((changed && (blocked || prevBlocked || yieldLastDist <= 1.6f)) || (yieldLastDist <= 1.6f && !RatePending(yieldNextCheck, id)))
			{
				yieldNextCheck[id] = RateStamp(YieldCheckInterval);
				PathfindingAI pft = agent.pathfindingAI;
				Debug.Log("[OfflineLaisserPasser] " + ((blocked && on) ? "hold" : "near") + " t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + id + " pos=" + agent.tr.position.x.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," + agent.tr.position.y.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " d=" + yieldLastDist.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " dot=" + yieldLastDot.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " dest=" + yieldLastDestX.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," + yieldLastDestY.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " moving=" + (yieldLastMoving ? "1" : "0") + " pathing=" + agent.pathing + " has=" + ((pft != null && pft.hasPath) ? "1" : "0") + " null=" + ((pft != null && pft.pathNull) ? "1" : "0") + " goal=" + agent.mostRecentGoalCode + " fdp=" + (agent.hasFinalDestPosition ? "1" : "0") + " vel=" + ((agent.rb != null) ? agent.rb.velocity.x.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," + agent.rb.velocity.y.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) : "0,0"));
			}
		}
		return on && blocked;
	}

	private static bool LaisserPasserCheck(Agent agent)
	{
		yieldLastDist = 99f;
		yieldLastDot = 0f;
		yieldLastDestX = 0f;
		yieldLastDestY = 0f;
		yieldLastMoving = false;
		if (agent.dead || agent.ghost || agent.dizzy || agent.jumped || agent.bouncy)
		{
			return false;
		}
		GameController gc = GameController.gameController;
		if (gc == null || !gc.serverPlayer || gc.multiplayerMode)
		{
			return false;
		}
		Agent pl = gc.playerAgent;
		if (pl == null || pl.dead || pl.ghost)
		{
			return false;
		}
		goalType g = agent.mostRecentGoalCode;
		if (g == goalType.Battle || g == goalType.Flee || g == goalType.FleeDanger)
		{
			return false;
		}
		PathfindingAI pf = agent.pathfindingAI;
		if (pf == null)
		{
			return false;
		}
		Vector3 a = agent.tr.position;
		Vector3 p = pl.tr.position;
		float dx = p.x - a.x;
		float dy = p.y - a.y;
		float d2 = dx * dx + dy * dy;
		float d = Mathf.Sqrt(d2);
		// moving = the NPC follows a path right now (goal pathing or a live path) or still moves
		// (velocity^2 > YieldMoveSpeedSqr = 0.2 u/s: the vanilla goals stop the path at 0.96 u and let the NPC glide).
		// An inactive NPC (no path, no velocity) is never frozen and never counts as a hold.
		bool moving = agent.pathing == 1 || pf.hasPath;
		if (!moving && agent.rb != null && agent.rb.velocity.sqrMagnitude > YieldMoveSpeedSqr)
		{
			moving = true;
		}
		yieldLastDist = d;
		yieldLastMoving = moving;
		if (!moving || d > YieldFrontDistance)
		{
			return false;
		}
		// intention: aim at the path destination when it is a real point, else the current
		// waypoint direction, else the velocity (the glide after the goal stopped its path).
		float tx = 0f;
		float ty = 0f;
		bool hasDir = false;
		if (agent.hasFinalDestPosition && (agent.finalDestPosition.x != 0f || agent.finalDestPosition.y != 0f) && (agent.finalDestPosition.x != a.x || agent.finalDestPosition.y != a.y))
		{
			tx = agent.finalDestPosition.x - a.x;
			ty = agent.finalDestPosition.y - a.y;
			hasDir = true;
		}
		else if (pf.dir.x != 0f || pf.dir.y != 0f)
		{
			tx = pf.dir.x;
			ty = pf.dir.y;
			hasDir = true;
		}
		else if (agent.rb != null && agent.rb.velocity.sqrMagnitude > YieldMoveSpeedSqr)
		{
			tx = agent.rb.velocity.x;
			ty = agent.rb.velocity.y;
			hasDir = true;
		}
		float dot = 0f;
		if (hasDir)
		{
			float t2 = tx * tx + ty * ty;
			if (t2 >= 0.0001f)
			{
				yieldLastDestX = a.x + tx;
				yieldLastDestY = a.y + ty;
				float den = d2 * t2;
				if (den > 1e-8f)
				{
					dot = (dx * tx + dy * ty) / Mathf.Sqrt(den);
					yieldLastDot = dot;
				}
			}
		}
		// a moving NPC is held at contact (d <= 0.8) whatever its direction; beyond contact
		// (0.8 < d <= 1.1) only when the player stands toward its move direction (cos >= 0.35).
		if (d <= YieldContactDistance)
		{
			return true;
		}
		return hasDir && dot >= 0.35f;
	}

	/// <summary>Per-NPC ambiance/greeting state (one dictionary entry instead of five).</summary>
	private sealed class AmbianceState
	{
		public float NextPoll;
		public float NextLine;
		public bool LineSeeded;
		public bool GreetReady = true;
		public float GreetNext;
		public float MuteTrace;
		public bool GreetOnceSeeded;
		public bool WillGreetOnce;
		public bool GreetNeutralBlocked;
	}
}
