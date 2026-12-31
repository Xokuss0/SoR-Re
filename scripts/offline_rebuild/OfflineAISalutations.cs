using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>Step 6: greetings and contextual ambient lines (sor.ai.salutations, sor.ai.ambiance).</summary>
public static partial class OfflineAI
{
	// ----- Step 6: greetings + contextual ambient lines (sor.ai.salutations, sor.ai.ambiance) -----

	private enum SpeakerStyle
	{
		Other,
		Poor,
		Rich,
		Authority,
		Criminal,
		Slavemaster
	}

	private static bool HasWord(string name, string token)
	{
		return name.IndexOf(token, StringComparison.Ordinal) >= 0;
	}

	/// <summary>Character style from the NPC name (rich/authority/criminal/poor/slavemaster).</summary>
	private static SpeakerStyle ClassifySpeaker(string agentName)
	{
		if (string.IsNullOrEmpty(agentName))
		{
			return SpeakerStyle.Other;
		}
		string n = agentName.ToLowerInvariant();
		if (HasWord(n, "slavemaster") || HasWord(n, "slave master"))
		{
			return SpeakerStyle.Slavemaster;
		}
		if (HasWord(n, "cop") || HasWord(n, "guard") || HasWord(n, "soldier") || HasWord(n, "bouncer")
			|| HasWord(n, "officer") || HasWord(n, "marshal") || HasWord(n, "sheriff") || HasWord(n, "warden")
			|| HasWord(n, "riot") || HasWord(n, "captain") || HasWord(n, "sergeant") || HasWord(n, "general")
			|| HasWord(n, "inspector") || HasWord(n, "operative") || HasWord(n, "security"))
		{
			return SpeakerStyle.Authority;
		}
		if (HasWord(n, "rich") || HasWord(n, "banker") || HasWord(n, "investor") || HasWord(n, "mayor")
			|| HasWord(n, "manager") || HasWord(n, "board") || HasWord(n, "aristocrat") || HasWord(n, "ceo")
			|| HasWord(n, "tycoon") || HasWord(n, "socialite") || HasWord(n, "snob") || HasWord(n, "landlord")
			|| HasWord(n, "yuppie") || HasWord(n, "diplomat") || HasWord(n, "gourmet") || HasWord(n, "shopper")
			|| HasWord(n, "loyalty") || HasWord(n, "lord") || HasWord(n, "lady"))
		{
			return SpeakerStyle.Rich;
		}
		if (HasWord(n, "hobo") || HasWord(n, "slum") || HasWord(n, "beggar") || HasWord(n, "tramp")
			|| HasWord(n, "vagrant") || HasWord(n, "bum") || HasWord(n, "shanty") || HasWord(n, "refugee")
			|| HasWord(n, "homeless") || HasWord(n, "urchin") || HasWord(n, "pauper") || HasWord(n, "slave"))
		{
			return SpeakerStyle.Poor;
		}
		if (HasWord(n, "gang") || HasWord(n, "mobster") || HasWord(n, "thief") || HasWord(n, "mugger")
			|| HasWord(n, "assassin") || HasWord(n, "cannibal") || HasWord(n, "bandit") || HasWord(n, "drug")
			|| HasWord(n, "dealer") || HasWord(n, "smuggler") || HasWord(n, "hitman") || HasWord(n, "robber")
			|| HasWord(n, "pirate") || HasWord(n, "mafia"))
		{
			return SpeakerStyle.Criminal;
		}
		return SpeakerStyle.Other;
	}

	private static SpeakerStyle SpeakerStyleOf(Agent agent)
	{
		return (agent == null) ? SpeakerStyle.Other : ClassifySpeaker(agent.agentName);
	}

	private static SpeakerStyle PlayerStyle(GameController gc)
	{
		if (gc == null || gc.playerAgent == null)
		{
			return SpeakerStyle.Other;
		}
		return ClassifySpeaker(gc.playerAgent.agentName);
	}

	private static int ThemeOf(GameController gc)
	{
		try
		{
			return gc != null ? gc.levelTheme : 0;
		}
		catch
		{
			return 0;
		}
	}

	private static string ThemeCategory(int theme)
	{
		switch (theme)
		{
		case 0:
			return "ambiance_slums";
		case 1:
			return "ambiance_industrial";
		case 2:
			return "ambiance_park";
		case 3:
			return "ambiance_downtown";
		case 4:
			return "ambiance_uptown";
		case 5:
			return "ambiance_mayor";
		default:
			return null;
		}
	}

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

	/// <summary>
	/// Greeting category from the NPC style, the player character and the level.
	/// - Slavemaster never uses a normal greeting (contempt/command lines only).
	/// - Rich/authority NPCs toward a poor player on floors 3..5 (downtown/uptown/mayor)
	///   use snob/police contempt lines, even if their relation is friendly.
	/// - Poor/criminal NPCs toward a rich player on floors 0..1 (slums/industrial) mock the rich.
	/// - Otherwise: relation to the player (friendly / hostile / neutral).
	/// </summary>
	private static string SalutationCategory(GameController gc, Agent agent, relStatus rel, SpeakerStyle style, SpeakerStyle playerStyle, int theme)
	{
		if (style == SpeakerStyle.Slavemaster)
		{
			return "salutation_slavemaster";
		}
		bool richFloor = theme >= 3;
		if (richFloor && playerStyle == SpeakerStyle.Poor)
		{
			if (style == SpeakerStyle.Rich)
			{
				return "salutation_snob_vers_pauvre";
			}
			if (style == SpeakerStyle.Authority)
			{
				return "salutation_flic_vers_pauvre";
			}
		}
		if (theme <= 1 && playerStyle == SpeakerStyle.Rich && (style == SpeakerStyle.Poor || style == SpeakerStyle.Criminal))
		{
			return "salutation_pauvre_vers_riche";
		}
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

	/// <summary>
	/// Context category (idea 9): recent loud noise, alert (danger nearby or speaker hostile/annoyed
	/// toward the player), slavemaster job lines, then theme/floor context (ambiance_slums/industrial/
	/// park/downtown/uptown/mayor mixed with niveau_1..15), class (metier_*), place, then outdoor mood.
	/// </summary>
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
		int theme = ThemeOf(gc);
		int lvl = 0;
		try
		{
			lvl = (gc != null && gc.sessionDataBig != null) ? gc.sessionDataBig.curLevel : 0;
		}
		catch
		{
			lvl = 0;
		}
		ambianceDebugCtx = (indoors ? "in" : "out") + "/n" + neighbors + "/t" + theme + "/l" + lvl + (danger ? "/danger" : "");
		if (Time.time - ambianceEventTime <= AmbianceEventWindow)
		{
			float ex = ambianceEventPos.x - agent.tr.position.x;
			float ey = ambianceEventPos.y - agent.tr.position.y;
			if (ex * ex + ey * ey <= AmbianceEventRange * AmbianceEventRange && GetLines("evenement_bruit") != null && UnityEngine.Random.value < 0.6f)
			{
				return "evenement_bruit";
			}
		}
		if (danger && GetLines("ambiance_alerte") != null)
		{
			return "ambiance_alerte";
		}
		string name = agent.agentName;
		if (SpeakerStyleOf(agent) == SpeakerStyle.Slavemaster && GetLines("metier_slavemaster") != null)
		{
			return "metier_slavemaster";
		}
		string themeCat = ThemeCategory(theme);
		string lvlCat = (lvl >= 1 && lvl <= 15) ? ("niveau_" + lvl) : null;
		bool hasTheme = themeCat != null && GetLines(themeCat) != null;
		bool hasLvl = lvlCat != null && GetLines(lvlCat) != null;
		if (hasTheme && hasLvl)
		{
			return (UnityEngine.Random.value < 0.4f) ? lvlCat : themeCat;
		}
		if (hasTheme)
		{
			return themeCat;
		}
		if (hasLvl)
		{
			return lvlCat;
		}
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
	/// Idea 7 greeting when the player comes in range (category from relation + NPC/player style + level)
	/// and idea 9 contextual ambient line; both use the vanilla 3 s speech bubble (Agent.Say): one bubble per
	/// NPC (never overwrite a bubble still showing), never in combat (Battle/Flee goal or inCombat).
	/// Neutral strangers speak at most one short "hi" once ever (40% chance); other greetings have a 60 s
	/// cooldown per NPC; ambiance lines are rare (40-90 s per NPC) with a 15 s global gap. PickLine uses a
	/// shuffle bag so lines from a category do not repeat until the pool is used up.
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
		// idea 7: greeting when the player comes close
		if (greet && d2 <= SalutationRange * SalutationRange && state.GreetReady)
		{
			relStatus rel = agent.relationships.GetRelCode(pl);
			SpeakerStyle style = SpeakerStyleOf(agent);
			SpeakerStyle playerStyle = PlayerStyle(gc);
			int theme = ThemeOf(gc);
			string cat = SalutationCategory(gc, agent, rel, style, playerStyle, theme);
			if (cat == "salutation_neutre")
			{
				// stranger: nothing, or a single short "hi" once ever (40% chance)
				if (!state.GreetOnceSeeded)
				{
					state.GreetOnceSeeded = true;
					state.WillGreetOnce = UnityEngine.Random.value < 0.4f;
				}
				if (state.WillGreetOnce && !state.GreetNeutralBlocked)
				{
					state.GreetNeutralBlocked = true;
					state.GreetReady = false;
					if (TryReserveAmbientLine())
					{
						string hi = PickLine(cat);
						if (hi != null)
						{
							AmbianceSay(agent, hi, "salutation", cat, rel, d);
							return;
						}
					}
				}
			}
			else if (state.GreetNext <= Time.time)
			{
				if (TryReserveAmbientLine())
				{
					string text = PickLine(cat);
					if (text != null)
					{
						AmbianceSay(agent, text, "salutation", cat, rel, d);
						state.GreetReady = false;
						state.GreetNext = RateStamp(SalutationCooldown);
						return;
					}
				}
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
