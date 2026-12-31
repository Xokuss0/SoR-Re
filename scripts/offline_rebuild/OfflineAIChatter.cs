using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>Step 7: neighbour chatter (sor.ai.chatter).</summary>
public static partial class OfflineAI
{
	// ----- Step 7: neighbour chatter (sor.ai.chatter) -----

	// Pair deadline (Time.time): random 8-18 s after load for the first exchange, 8-18 s after each exchange.
	private static readonly Dictionary<long, float> chatterPairNext = new Dictionary<long, float>();
	// Per-NPC cooldown (Time.time): 30 s after an exchange.
	private static readonly Dictionary<int, float> chatterAgentNext = new Dictionary<int, float>();
	// Scratch list of idle, eligible NPCs for one scan (no allocation per frame).
	private static readonly List<Agent> chatterIdle = new List<Agent>(64);
	private static float chatterNextScan;
	private static float chatterNextExchange;
	private static float chatterLevelStart;
	private static bool chatterPendingReply;
	private static float chatterReplyAt;
	private static Agent chatterReplyAgent;
	private static Agent chatterReplyPartner;
	private static string chatterReplyText;

	private static bool ChatterEligible(Agent agent)
	{
		if (agent == null || agent.isPlayer != 0 || agent.dead || agent.ghost || agent.objectAgent || agent.brain == null || !agent.brain.active)
		{
			return false;
		}
		if (agent.sleeping || agent.dizzy || agent.frozen || agent.oma.hidden || agent.oma.sittingDir != 0 || agent.inCombat)
		{
			return false;
		}
		goalType g = agent.mostRecentGoalCode;
		if (g == goalType.Battle || g == goalType.Flee || g == goalType.FleeDanger)
		{
			return false;
		}
		// idle: the NPC is not walking anywhere (no goal path, no pathfinding path)
		if (agent.pathing == 1)
		{
			return false;
		}
		PathfindingAI pf = agent.pathfindingAI;
		if (pf != null && pf.hasPath)
		{
			return false;
		}
		return true;
	}

	private static bool ChatterBubbleBusy(Agent agent)
	{
		return agent.talkText != null && agent.talkText.isActive && agent.talkText.textTimer > 0.05f;
	}

	private static long ChatterPairKey(int a, int b)
	{
		if (a > b)
		{
			int swap = a;
			a = b;
			b = swap;
		}
		return ((long)a << 32) | (long)(uint)b;
	}

	private static void ChatterLogSay(Agent speaker, Agent partner, string kind, float d, string text)
	{
		if (!TraceTemoignage)
		{
			return;
		}
		Debug.Log("[OfflineBavardage] say t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " sinceLoad=" + Time.timeSinceLevelLoad.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + speaker.agentName + "#" + speaker.GetInstanceID() + " partner=" + partner.agentName + "#" + partner.GetInstanceID() + " kind=" + kind + " cat=bavardage_" + kind + " d=" + d.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " text=" + text);
	}

	private static void ChatterClearPending()
	{
		chatterPendingReply = false;
		chatterReplyAt = 0f;
		chatterReplyAgent = null;
		chatterReplyPartner = null;
		chatterReplyText = null;
	}

	private static void ChatterCancelPending(string reason)
	{
		Agent responder = chatterReplyAgent;
		ChatterClearPending();
		if (TraceTemoignage && responder != null)
		{
			Debug.Log("[OfflineBavardage] cancel t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + responder.agentName + "#" + responder.GetInstanceID() + " reason=" + reason);
		}
	}

	private static void ChatterDeliverReply()
	{
		Agent responder = chatterReplyAgent;
		Agent opener = chatterReplyPartner;
		string text = chatterReplyText;
		if (text == null || responder == null || opener == null)
		{
			ChatterClearPending();
			return;
		}
		if (!ChatterEligible(responder) || ChatterBubbleBusy(responder))
		{
			ChatterCancelPending("state");
			return;
		}
		float dx = responder.tr.position.x - opener.tr.position.x;
		float dy = responder.tr.position.y - opener.tr.position.y;
		float d2 = dx * dx + dy * dy;
		if (d2 > ChatterPairRange * ChatterPairRange)
		{
			ChatterCancelPending("range");
			return;
		}
		ChatterClearPending();
		responder.Say(text);
		ChatterLogSay(responder, opener, "reponse", Mathf.Sqrt(d2), text);
	}

	/// <summary>
	/// Step 7 hook (top of Agent.AgentUpdate, once per agent per frame; the first caller runs one scan
	/// every 0.25 s). Fast return when sor.ai.chatter is off (vanilla: no scan, no bubble, no lookup).
	/// Two idle NPCs within 3 u exchange a bavardage_ouverture then a bavardage_reponse (1.2 s later):
	/// vanilla 3 s bubble (Agent.Say), one bubble per NPC, never the player, never in combat/flee,
	/// first exchange at least 8 s after level load, then a random 8-18 s delay per pair, a 30 s
	/// cooldown per NPC, and a global 6 s gap between two exchanges. No effect on gameplay.
	/// A pending reply is cancelled (trace cancel reason=dead) when the player is dead or ghost.
	/// </summary>
	public static void ChatterTick(Agent caller)
	{
		if (!Chatter)
		{
			if (chatterPendingReply)
			{
				ChatterClearPending();
			}
			return;
		}
		if (Time.time < chatterNextScan)
		{
			return;
		}
		chatterNextScan = Time.time + ChatterPollInterval;
		GameController gc = GameController.gameController;
		if (gc == null || gc.agentList == null || !gc.serverPlayer || gc.multiplayerMode)
		{
			if (chatterPendingReply)
			{
				ChatterClearPending();
			}
			return;
		}
		Agent pl = gc.playerAgent;
		if (pl == null || pl.dead || pl.ghost)
		{
			if (chatterPendingReply)
			{
				ChatterCancelPending("dead");
			}
			return;
		}
		if (chatterPendingReply)
		{
			if (Time.time < chatterReplyAt)
			{
				return;
			}
			ChatterDeliverReply();
		}
		if (Time.time < chatterNextExchange)
		{
			return;
		}
		if (!chatterInit)
		{
			chatterInit = true;
			chatterLevelStart = Time.time - Time.timeSinceLevelLoad;
			chatterNextExchange = Time.time + ChatterMinDelay;
		}
		if (Time.timeSinceLevelLoad < ChatterMinDelay)
		{
			return;
		}
		List<Agent> list = gc.agentList;
		List<Agent> idle = chatterIdle;
		idle.Clear();
		for (int i = 0; i < list.Count; i++)
		{
			Agent a = list[i];
			if (ChatterEligible(a) && !ChatterBubbleBusy(a))
			{
				idle.Add(a);
			}
		}
		if (idle.Count < 2)
		{
			return;
		}
		if (chatterPairNext.Count > 512)
		{
			chatterPairNext.Clear();
		}
		if (chatterAgentNext.Count > 512)
		{
			chatterAgentNext.Clear();
		}
		for (int i = 0; i < idle.Count; i++)
		{
			Agent a = idle[i];
			int aid = a.GetInstanceID();
			if (RatePending(chatterAgentNext, aid))
			{
				continue;
			}
			Vector3 pa = a.tr.position;
			for (int j = i + 1; j < idle.Count; j++)
			{
				Agent b = idle[j];
				int bid = b.GetInstanceID();
				if (RatePending(chatterAgentNext, bid))
				{
					continue;
				}
				float dx = b.tr.position.x - pa.x;
				float dy = b.tr.position.y - pa.y;
				float d2 = dx * dx + dy * dy;
				if (d2 > ChatterPairRange * ChatterPairRange)
				{
					continue;
				}
				long key = ChatterPairKey(aid, bid);
				float next;
				if (!chatterPairNext.TryGetValue(key, out next))
				{
					next = chatterLevelStart + UnityEngine.Random.Range(ChatterMinDelay, ChatterMaxDelay);
					chatterPairNext[key] = next;
					if (TraceTemoignage)
					{
						Debug.Log("[OfflineBavardage] pair t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " a=" + a.agentName + "#" + aid + " b=" + b.agentName + "#" + bid + " d=" + Mathf.Sqrt(d2).ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " next=" + next.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture));
					}
					continue;
				}
				if (Time.time < next)
				{
					continue;
				}
				string opening = null;
				string reply = null;
				string pair = PickLine("bavardage_paire");
				if (pair != null)
				{
					int sep = pair.IndexOf("||", StringComparison.Ordinal);
					if (sep > 0 && sep + 2 < pair.Length)
					{
						opening = pair.Substring(0, sep).Trim();
						reply = pair.Substring(sep + 2).Trim();
					}
				}
				if (string.IsNullOrEmpty(opening) || string.IsNullOrEmpty(reply))
				{
					opening = PickLine("bavardage_ouverture");
					reply = PickLine("bavardage_reponse");
				}
				if (opening == null || reply == null)
				{
					return;
				}
				float d = Mathf.Sqrt(d2);
				a.Say(opening);
				ChatterLogSay(a, b, "ouverture", d, opening);
				chatterPendingReply = true;
				chatterReplyAt = Time.time + ChatterReplyDelay;
				chatterReplyAgent = b;
				chatterReplyPartner = a;
				chatterReplyText = reply;
				chatterNextExchange = Time.time + ChatterGlobalGap;
				chatterAgentNext[aid] = Time.time + ChatterCooldown;
				chatterAgentNext[bid] = Time.time + ChatterCooldown;
				chatterPairNext[key] = Time.time + UnityEngine.Random.Range(ChatterMinDelay, ChatterMaxDelay);
				return;
			}
		}
	}
}
