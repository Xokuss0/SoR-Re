using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>Step 6: greetings and contextual ambient lines (sor.ai.salutations, sor.ai.ambiance).</summary>
public static partial class OfflineAI
{
	// ----- Step 6: greetings + contextual ambient lines (sor.ai.salutations, sor.ai.ambiance) -----

	/// <summary>Called by SpawnerMain.SpawnNoise: remembers the last loud noise as a recent event (idea 9 context).</summary>
	public static void AmbianceNoteNoise(Vector3 pos, float volume)
	{
		if (volume < 1f)
		{
			return;
		}
		ambianceEventTime = Time.time;
		ambianceEventPos = pos;
	}

	private static string SalutationCategory(relStatus rel)
	{
		if (rel == relStatus.Friendly || rel == relStatus.Loyal || rel == relStatus.Aligned)
		{
			return "salutation_amicale";
		}
		if (rel == relStatus.Hostile || rel == relStatus.Annoyed)
		{
			return "salutation_hostile";
		}
		return "salutation_neutre";
	}

	/// <summary>Context category (idea 9): recent loud noise, alert (danger nearby or speaker hostile/annoyed
	/// toward the player), class (metier_*), place, then outdoor mood: busy street (ambiance_ville,
	/// >= 4 neighbours), calm (ambiance_calme, <= 1 neighbour), else lieu_exterieur.</summary>
	private static string AmbianceCategory(Agent agent)
	{
		GameController gc = GameController.gameController;
		bool danger = false;
		if (gc != null && gc.playerAgent != null)
		{
			relStatus rel = agent.relationships.GetRelCode(gc.playerAgent);
			if (rel == relStatus.Hostile || rel == relStatus.Annoyed)
			{
				danger = true;
			}
		}
		int neighbors = 0;
		bool indoors = gc != null && gc.tileInfo != null && gc.tileInfo.IsIndoors(agent.tr.position);
		if (gc != null && gc.agentList != null)
		{
			float px = agent.tr.position.x;
			float py = agent.tr.position.y;
			float r2 = AmbianceContextRange * AmbianceContextRange;
			List<Agent> list = gc.agentList;
			for (int i = 0; i < list.Count; i++)
			{
				Agent other = list[i];
				if (other == null || other == agent || other.isPlayer != 0 || other.dead || other.ghost || other.objectAgent)
				{
					continue;
				}
				float ox = other.tr.position.x - px;
				float oy = other.tr.position.y - py;
				if (ox * ox + oy * oy > r2)
				{
					continue;
				}
				neighbors++;
				if (!danger && (other.inCombat || other.mostRecentGoalCode == goalType.Battle || other.mostRecentGoalCode == goalType.Flee || other.mostRecentGoalCode == goalType.FleeDanger))
				{
					danger = true;
				}
			}
		}
		ambianceDebugCtx = (indoors ? "in" : "out") + "/n" + neighbors + (danger ? "/danger" : "");
		if (Time.time - ambianceEventTime <= AmbianceEventWindow)
		{
			float ex = ambianceEventPos.x - agent.tr.position.x;
			float ey = ambianceEventPos.y - agent.tr.position.y;
			if (ex * ex + ey * ey <= AmbianceEventRange * AmbianceEventRange && GetLines("evenement_bruit") != null)
			{
				return "evenement_bruit";
			}
		}
		if (danger && GetLines("ambiance_alerte") != null)
		{
			return "ambiance_alerte";
		}
		string name = agent.agentName;
		if (!string.IsNullOrEmpty(name))
		{
			string jobCat = "metier_" + name.ToLowerInvariant();
			if (GetLines(jobCat) != null)
			{
				return jobCat;
			}
		}
		if (indoors && GetLines("lieu_interieur") != null)
		{
			return "lieu_interieur";
		}
		if (!indoors)
		{
			if (neighbors >= AmbianceCityMinNeighbors && GetLines("ambiance_ville") != null)
			{
				return "ambiance_ville";
			}
			if (neighbors <= AmbianceCalmMaxNeighbors && GetLines("ambiance_calme") != null)
			{
				return "ambiance_calme";
			}
			if (GetLines("lieu_exterieur") != null)
			{
				return "lieu_exterieur";
			}
		}
		return "ambiance_calme";
	}

	/// <summary>Readable state label for the [OfflineAmbiance] mute trace: first matching flag, else "ok".</summary>
	private static string AmbianceStateName(Agent agent)
	{
		if (agent.sleeping)
		{
			return "sleep";
		}
		if (agent.dizzy)
		{
			return "dizzy";
		}
		if (agent.frozen)
		{
			return "frozen";
		}
		if (agent.oma.hidden)
		{
			return "hidden";
		}
		if (agent.oma.sittingDir != 0)
		{
			return "sitting";
		}
		if (agent.inCombat)
		{
			return "inCombat";
		}
		return "ok";
	}

	/// <summary>Trace only (SOR_AI_TRACE=1): an NPC skipped by the "never in combat / out of context" rule (at most one line per 2 s per NPC).</summary>
	private static void AmbianceMute(Agent agent, string reason)
	{
		if (!TraceTemoignage)
		{
			return;
		}
		int id = agent.GetInstanceID();
		AmbianceState muteState;
		if (!ambianceStates.TryGetValue(id, out muteState))
		{
			muteState = new AmbianceState();
			ambianceStates[id] = muteState;
		}
		if (muteState.MuteTrace > Time.time)
		{
			return;
		}
		muteState.MuteTrace = Time.time + AmbianceMuteTraceInterval;
		Debug.Log("[OfflineAmbiance] mute t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + id + " reason=" + reason + " goal=" + agent.mostRecentGoalCode + " inCombat=" + (agent.inCombat ? "1" : "0") + " state=" + AmbianceStateName(agent));
	}

	private static void AmbianceSay(Agent agent, string text, string kind, string category, relStatus rel, float d)
	{
		agent.Say(text);
		if (TraceTemoignage)
		{
			Debug.Log("[OfflineAmbiance] say t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + agent.GetInstanceID() + " kind=" + kind + " cat=" + category + " rel=" + rel + " d=" + d.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + (kind == "ambiance" ? " ctx=" + ambianceDebugCtx : "") + " text=" + text);
		}
	}

	/// <summary>
	/// Step 6 hook (top of Agent.AgentUpdate, once per agent per frame).
	/// Fast return when sor.ai.salutations and sor.ai.ambiance are both off (vanilla: no bubble, no lookup).
	/// Idea 7 greeting when the player comes in range (category from the NPC relation to the player) and
	/// idea 9 contextual ambient line; both use the vanilla 3 s speech bubble (Agent.Say): one bubble per
	/// NPC (never overwrite a bubble still showing), never in combat (Battle/Flee goal or inCombat),
	/// rate limited per NPC (salutation 30 s cooldown, ambiance 8-18 s random delay) plus the global 4 s gap.
	/// No allocation per frame (per-NPC dictionaries, one entry per agent).
	/// </summary>
	public static void AmbianceTick(Agent agent)
	{
		bool greet = Salutations;
		bool amb = Ambiance;
		if (!greet && !amb)
		{
			return;
		}
		if (agent == null || agent.isPlayer != 0 || agent.dead || agent.ghost || agent.objectAgent || agent.brain == null || !agent.brain.active)
		{
			return;
		}
		GameController gc = GameController.gameController;
		if (gc == null || !gc.serverPlayer || gc.multiplayerMode)
		{
			return;
		}
		Agent pl = gc.playerAgent;
		if (pl == null || pl.dead || pl.ghost)
		{
			return;
		}
		int id = agent.GetInstanceID();
		if (ambianceStates.Count > 512)
		{
			ambianceStates.Clear();
		}
		AmbianceState state;
		if (!ambianceStates.TryGetValue(id, out state))
		{
			state = new AmbianceState();
			ambianceStates[id] = state;
		}
		if (state.NextPoll > Time.time)
		{
			return;
		}
		state.NextPoll = Time.time + AmbiancePollInterval;
		float dx = pl.tr.position.x - agent.tr.position.x;
		float dy = pl.tr.position.y - agent.tr.position.y;
		float d2 = dx * dx + dy * dy;
		// a greeting becomes available again once the player went away
		if (d2 > SalutationResetRange * SalutationResetRange)
		{
			state.GreetReady = true;
		}
		// silence out of context: asleep, dizzy, frozen, hidden, sitting, fighting
		if (agent.sleeping || agent.dizzy || agent.frozen || agent.oma.hidden || agent.oma.sittingDir != 0 || agent.inCombat)
		{
			AmbianceMute(agent, "state");
			return;
		}
		goalType g = agent.mostRecentGoalCode;
		if (g == goalType.Battle || g == goalType.Flee || g == goalType.FleeDanger)
		{
			AmbianceMute(agent, "combat");
			return;
		}
		// one bubble per NPC: never overwrite a bubble that is still showing (vanilla 3 s timer)
		if (agent.talkText != null && agent.talkText.isActive && agent.talkText.textTimer > 0.05f)
		{
			return;
		}
		bool lineReady = state.LineSeeded && state.NextLine <= Time.time;
		if (!state.LineSeeded)
		{
			// first time this NPC is seen: random delay before its first line (no chorus at load)
			state.NextLine = Time.time + UnityEngine.Random.Range(AmbianceMinDelay, AmbianceMaxDelay);
			state.LineSeeded = true;
			lineReady = false;
		}
		float d = Mathf.Sqrt(d2);
		// idea 7: greeting when the player comes close, category from the relation to the player
		// (not tied to the ambient delay: immediate when in range, then 30 s cooldown per NPC)
		bool greetCooldown = state.GreetNext > Time.time;
		if (greet && !greetCooldown && d2 <= SalutationRange * SalutationRange && state.GreetReady)
		{
			relStatus rel = agent.relationships.GetRelCode(pl);
			string cat = SalutationCategory(rel);
			string text = PickLine(cat);
			if (text != null && TryReserveAmbientLine())
			{
				AmbianceSay(agent, text, "salutation", cat, rel, d);
				state.GreetReady = false;
				state.GreetNext = RateStamp(SalutationCooldown);
				return;
			}
		}
		// idea 9: contextual ambient line while the player is nearby
		if (amb && lineReady && d2 <= AmbianceRange * AmbianceRange)
		{
			string cat = AmbianceCategory(agent);
			string text = PickLine(cat);
			if (text != null && TryReserveAmbientLine())
			{
				AmbianceSay(agent, text, "ambiance", cat, agent.relationships.GetRelCode(pl), d);
				state.NextLine = RateStamp(UnityEngine.Random.Range(AmbianceMinDelay, AmbianceMaxDelay));
			}
		}
	}
}
