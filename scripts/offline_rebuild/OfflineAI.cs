using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>
/// Optional offline AI / ambience settings, guards, rate limits and text loading.
/// Step 1 provides the shared plumbing for the F1 menu pages (IA / Ambiance).
/// Defaults are "IA classique": every optional behavior is off, so the original
/// game code path runs unchanged. Settings live in PlayerPrefs (sor.ai.*) and
/// are never stored in .ssvsave. Feature getters always return false in
/// multiplayer (gc.multiplayerMode).
/// </summary>
public static class OfflineAI
{
	public const string PrefClassic = "sor.ai.classic";
	public const string PrefCuriosite = "sor.ai.curiosite";
	// Legacy step-1 key, kept as fallback and mirrored on writes so old prefs survive.
	public const string PrefCuriosity = "sor.ai.curiosity";
	public const string PrefLaisserPasser = "sor.ai.laisserpasser";
	// Legacy step-1 key, kept as fallback and mirrored on writes so old prefs survive.
	public const string PrefYield = "sor.ai.yield";
	public const string PrefErrands = "sor.ai.errands";
	public const string PrefTemoignage = "sor.ai.temoignage";
	// Legacy step-1 key, kept as fallback and mirrored on writes so old prefs survive.
	public const string PrefGangAlert = "sor.ai.gangAlert";
	// Step 6 canonical keys (ideas 7 and 9), with the step-1 keys kept as fallback and mirrored on writes.
	public const string PrefSalutations = "sor.ai.salutations";
	public const string PrefGreetings = "sor.ai.greetings";
	public const string PrefChatter = "sor.ai.chatter";
	public const string PrefAmbiance = "sor.ai.ambiance";
	public const string PrefAmbient = "sor.ai.ambient";

	public const string TextRelativePath = "StreamingAssets/OfflineAI/repliques.txt";
	public const string TextSubDirectory = "OfflineAI";
	public const string TextFileName = "repliques.txt";
	public const float MinAmbientGapSeconds = 4f;
	// Step 2 "Curiosite prudente" tuning (used by GoalNoiseReact).
	public const float CuriositeSafeStopDistance = 6f;
	public const float CuriositeCloseSourceDistance = 2.5f;
	public const float CuriositeCheckInterval = 0.25f;
	// Step 4 "Alerte de gang sur temoignage" tuning (used by Relationships/Noise).
	public const float TemoignageSightRange = 9f;
	public const float TemoignageHearRange = 6f;
	public const float TemoignageWitnessCooldown = 2f;
	// Step 5 "Laisser passer" tuning (used by Movement/PathfindingAI).
	public const float YieldCheckInterval = 0.1f;
	public const float YieldFrontDistance = 1.1f;
	public const float YieldContactDistance = 0.8f;
	// Velocity squared above which an NPC still counts as moving (0.04 = 0.2 u/s: the vanilla goals stop the path at 0.96 u and let the NPC glide).
	public const float YieldMoveSpeedSqr = 0.04f;
	// Step 5 v5 per-NPC hold cap: an NPC yields at most YieldMaxHoldSeconds in a row, then gives up and is
	// exempt from the yield rule for YieldGiveUpReprieveSeconds so it can walk past the player.
	public const float YieldMaxHoldSeconds = 4.5f;
	public const float YieldGiveUpReprieveSeconds = 20f;
	// Step 5 per-NPC maps are pruned by targeted eviction above this size; live holds and active reprieves stay.
	private const int YieldDictionaryLimit = 512;
	// Step 6 "Salutations + repliques d'ambiance" tuning (used by AgentUpdate hook).
	public const float SalutationRange = 2.5f;
	public const float SalutationResetRange = 4f;
	public const float SalutationCooldown = 30f;
	public const float AmbianceRange = 9f;
	public const float AmbianceMinDelay = 8f;
	public const float AmbianceMaxDelay = 18f;
	public const float AmbiancePollInterval = 0.25f;
	public const float AmbianceEventWindow = 12f;
	public const float AmbianceEventRange = 10f;
	// Step 7 "Bavardages entre voisins" tuning (used by ChatterTick).
	public const float ChatterPairRange = 3f;
	public const float ChatterMinDelay = 8f;
	public const float ChatterMaxDelay = 18f;
	public const float ChatterCooldown = 30f;
	public const float ChatterPollInterval = 0.25f;
	public const float ChatterReplyDelay = 1.2f;
	public const float ChatterGlobalGap = 6f;
	// Trace-only throttle for [OfflineAmbiance] mute lines (SOR_AI_TRACE=1).
	private const float AmbianceMuteTraceInterval = 2f;

	// Diagnostic trace only when SOR_AI_TRACE is set; no allocation when unset.
	public static readonly bool TraceCuriosite = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("SOR_AI_TRACE"));
	public static readonly bool TraceTemoignage = TraceCuriosite;

	private static bool initialized;
	private static bool classicMode = true;
	private static bool curiosite;
	private static bool curiosity;
	private static bool yieldToPlayer;
	private static bool errands;
	private static bool gangAlert;
	private static bool temoignage;
	private static bool salutations;
	private static bool greetings;
	private static bool chatter;
	private static bool chatterInit;
	private static bool ambiance;
	private static bool ambient;
	private static readonly Dictionary<int, float> ambianceNextPoll = new Dictionary<int, float>();
	private static readonly Dictionary<int, float> ambianceNextLine = new Dictionary<int, float>();
	private static readonly Dictionary<int, bool> ambianceGreetReady = new Dictionary<int, bool>();
	private static readonly Dictionary<int, float> ambianceGreetNext = new Dictionary<int, float>();
	private static readonly Dictionary<int, float> ambianceMuteTrace = new Dictionary<int, float>();
	private static float ambianceEventTime = -999f;
	private static Vector3 ambianceEventPos;

	private static bool textsInitialized;
	private static bool textsAvailable;
	private static int textLineCount;
	private static int textCategoryCount;
	private static string textCategorySummary = "";
	private static Dictionary<string, string[]> textLines = new Dictionary<string, string[]>();
	private static System.Random textRandom = new System.Random(Environment.TickCount);
	private static float nextAmbientLineTime;

	public static bool ClassicMode
	{
		get
		{
			EnsureInitialized();
			return classicMode;
		}
	}

	public static bool Curiosite
	{
		get { return Feature(curiosite); }
	}

	public static bool Curiosity
	{
		get { return Feature(curiosite); }
	}

	public static bool YieldToPlayer
	{
		get { return Feature(yieldToPlayer); }
	}

	public static bool LaisserPasser
	{
		get { return Feature(yieldToPlayer); }
	}

	public static bool Errands
	{
		get { return Feature(errands); }
	}

	public static bool GangAlert
	{
		get { return Feature(gangAlert); }
	}

	public static bool Temoignage
	{
		get { return Feature(temoignage); }
	}

	public static bool Salutations
	{
		get { return Feature(salutations); }
	}

	public static bool Greetings
	{
		get { return Feature(salutations); }
	}

	public static bool Ambiance
	{
		get { return Feature(ambiance); }
	}

	public static bool Chatter
	{
		get { return Feature(chatter); }
	}

	public static bool Ambient
	{
		get { return Feature(ambiance); }
	}

	private static bool Feature(bool stored)
	{
		EnsureInitialized();
		if (classicMode || !stored)
		{
			return false;
		}
		return !IsMultiplayer();
	}

	private static bool IsMultiplayer()
	{
		GameController gc = GameController.gameController;
		return gc != null && gc.multiplayerMode;
	}

	public static void EnsureInitialized()
	{
		if (!initialized)
		{
			Reload();
		}
	}

	/// <summary>
	/// Reads sor.ai.* from PlayerPrefs and applies them immediately (hot).
	/// classic=1 forces every optional behavior off (original game path).
	/// </summary>
	public static void Reload()
	{
		classicMode = PlayerPrefs.GetInt(PrefClassic, 1) != 0;
		bool on = !classicMode;
		int curiositeValue;
		if (PlayerPrefs.HasKey(PrefCuriosite))
		{
			curiositeValue = PlayerPrefs.GetInt(PrefCuriosite, 0);
		}
		else
		{
			curiositeValue = PlayerPrefs.GetInt(PrefCuriosity, 0);
		}
		curiosite = on && curiositeValue != 0;
		curiosity = curiosite;
		int yieldValue;
		if (PlayerPrefs.HasKey(PrefLaisserPasser))
		{
			yieldValue = PlayerPrefs.GetInt(PrefLaisserPasser, 0);
		}
		else
		{
			yieldValue = PlayerPrefs.GetInt(PrefYield, 0);
		}
		yieldToPlayer = on && yieldValue != 0;
		errands = on && PlayerPrefs.GetInt(PrefErrands, 0) != 0;
		int temoignageValue;
		if (PlayerPrefs.HasKey(PrefTemoignage))
		{
			temoignageValue = PlayerPrefs.GetInt(PrefTemoignage, 0);
		}
		else
		{
			temoignageValue = PlayerPrefs.GetInt(PrefGangAlert, 0);
		}
		temoignage = on && temoignageValue != 0;
		gangAlert = temoignage;
		int salutationsValue;
		if (PlayerPrefs.HasKey(PrefSalutations))
		{
			salutationsValue = PlayerPrefs.GetInt(PrefSalutations, 0);
		}
		else
		{
			salutationsValue = PlayerPrefs.GetInt(PrefGreetings, 0);
		}
		salutations = on && salutationsValue != 0;
		greetings = salutations;
		int ambianceValue;
		if (PlayerPrefs.HasKey(PrefAmbiance))
		{
			ambianceValue = PlayerPrefs.GetInt(PrefAmbiance, 0);
		}
		else
		{
			ambianceValue = PlayerPrefs.GetInt(PrefAmbient, 0);
		}
		ambiance = on && ambianceValue != 0;
		ambient = ambiance;
		chatter = on && PlayerPrefs.GetInt(PrefChatter, 0) != 0;
		chatterInit = false;
		initialized = true;
		Debug.Log("[OfflineAI] prefs classic=" + (classicMode ? "1" : "0")
			+ " curiosity=" + (curiosity ? "1" : "0")
			+ " yield=" + (yieldToPlayer ? "1" : "0")
			+ " laisserpasser=" + (yieldToPlayer ? "1" : "0")
			+ " errands=" + (errands ? "1" : "0")
			+ " gangAlert=" + (gangAlert ? "1" : "0")
			+ " greetings=" + (greetings ? "1" : "0")
			+ " chatter=" + (chatter ? "1" : "0")
			+ " ambient=" + (ambient ? "1" : "0")
			+ " curiosite=" + (curiosite ? "1" : "0")
			+ " temoignage=" + (temoignage ? "1" : "0")
			+ " salutations=" + (salutations ? "1" : "0")
			+ " ambiance=" + (ambiance ? "1" : "0"));
		if (!textsInitialized)
		{
			ReloadTexts();
		}
	}

	// ----- Text file (StreamingAssets/OfflineAI/repliques.txt, editable without rebuild) -----

	public static bool TextsAvailable
	{
		get
		{
			EnsureTextsLoaded();
			return textsAvailable;
		}
	}

	public static int TextLineCount
	{
		get
		{
			EnsureTextsLoaded();
			return textLineCount;
		}
	}

	public static int TextCategoryCount
	{
		get
		{
			EnsureTextsLoaded();
			return textCategoryCount;
		}
	}

	public static string TextCategorySummary
	{
		get
		{
			EnsureTextsLoaded();
			return textCategorySummary;
		}
	}

	public static string TextFullPath
	{
		get
		{
			try
			{
				return Path.Combine(Application.streamingAssetsPath, TextSubDirectory, TextFileName);
			}
			catch
			{
				return "";
			}
		}
	}

	public static void EnsureTextsLoaded()
	{
		if (!textsInitialized)
		{
			ReloadTexts();
		}
	}

	/// <summary>
	/// Loads "categorie|texte" lines. A missing or unreadable file is not an
	/// error: every lookup simply returns no text and the game continues.
	/// </summary>
	public static void ReloadTexts()
	{
		textsInitialized = true;
		textsAvailable = false;
		textLineCount = 0;
		textCategoryCount = 0;
		textCategorySummary = "";
		textLines.Clear();
		string path = TextFullPath;
		if (string.IsNullOrEmpty(path) || !File.Exists(path))
		{
			Debug.Log("[OfflineAI] textes: fichier absent (" + TextRelativePath + "): aucun texte");
			return;
		}
		try
		{
			string[] lines = File.ReadAllLines(path, Encoding.UTF8);
			Dictionary<string, List<string>> temp = new Dictionary<string, List<string>>();
			for (int i = 0; i < lines.Length; i++)
			{
				string line = lines[i];
				if (line == null)
				{
					continue;
				}
				line = line.Trim();
				if (line.Length == 0 || line[0] == '#')
				{
					continue;
				}
				int sep = line.IndexOf('|');
				if (sep <= 0 || sep >= line.Length - 1)
				{
					continue;
				}
				string category = line.Substring(0, sep).Trim();
				string text = line.Substring(sep + 1).Trim();
				if (category.Length == 0 || text.Length == 0)
				{
					continue;
				}
				List<string> list;
				if (!temp.TryGetValue(category, out list))
				{
					list = new List<string>();
					temp[category] = list;
				}
				list.Add(text);
				textLineCount++;
			}
			List<string> names = new List<string>(temp.Keys);
			names.Sort(StringComparer.Ordinal);
			StringBuilder summary = new StringBuilder();
			for (int i = 0; i < names.Count; i++)
			{
				string name = names[i];
				textLines[name] = temp[name].ToArray();
				if (i > 0)
				{
					summary.Append(", ");
				}
				summary.Append(name);
			}
			textCategoryCount = names.Count;
			textCategorySummary = summary.ToString();
			textsAvailable = textCategoryCount > 0 && textLineCount > 0;
			Debug.Log("[OfflineAI] textes: " + textLineCount + " repliques, " + textCategoryCount + " categories (" + TextRelativePath + ")" + (textsAvailable ? "" : " - aucune replique valide"));
		}
		catch (Exception e)
		{
			textsAvailable = false;
			textLineCount = 0;
			textCategoryCount = 0;
			textCategorySummary = "";
			textLines.Clear();
			Debug.LogWarning("[OfflineAI] textes: lecture impossible (" + e.GetType().Name + "): aucun texte");
		}
	}

	public static string[] GetLines(string category)
	{
		EnsureTextsLoaded();
		if (string.IsNullOrEmpty(category))
		{
			return null;
		}
		string[] lines;
		if (textLines.TryGetValue(category, out lines))
		{
			return lines;
		}
		return null;
	}

	public static string PickLine(string category)
	{
		string[] lines = GetLines(category);
		if (lines == null || lines.Length == 0)
		{
			return null;
		}
		if (lines.Length == 1)
		{
			return lines[0];
		}
		return lines[textRandom.Next(lines.Length)];
	}

	// ----- Frequency limits (Time.time based, no allocation) -----

	/// <summary>True when the given timestamp (Time.time) has been reached.</summary>
	public static bool RateReady(float nextAllowedTime)
	{
		return Time.time >= nextAllowedTime;
	}

	/// <summary>Returns a new cooldown deadline to store on the caller side.</summary>
	public static float RateStamp(float cooldownSeconds)
	{
		return Time.time + Mathf.Max(0f, cooldownSeconds);
	}

	/// <summary>Consumes one event slot if the stored deadline has been reached.</summary>
	public static bool TryConsume(ref float nextAllowedTime, float cooldownSeconds)
	{
		if (Time.time < nextAllowedTime)
		{
			return false;
		}
		nextAllowedTime = Time.time + Mathf.Max(0f, cooldownSeconds);
		return true;
	}

	/// <summary>True when the map holds a deadline for this id that is still in the future.</summary>
	private static bool RatePending(Dictionary<int, float> deadlines, int id)
	{
		float next;
		return deadlines.TryGetValue(id, out next) && Time.time < next;
	}

	/// <summary>True when the map holds a deadline for this id and it has been reached.</summary>
	private static bool RatePassed(Dictionary<int, float> deadlines, int id)
	{
		float next;
		return deadlines.TryGetValue(id, out next) && Time.time >= next;
	}

	/// <summary>Common per-id rate limiter (Time.time deadlines): consumes one slot when the stored deadline has
	/// been reached, stamps the new deadline, and clears the map when it grows past maxEntries.</summary>
	private static bool TryConsumeFor(Dictionary<int, float> deadlines, int id, float cooldownSeconds, int maxEntries)
	{
		if (RatePending(deadlines, id))
		{
			return false;
		}
		if (deadlines.Count > maxEntries)
		{
			deadlines.Clear();
		}
		deadlines[id] = RateStamp(cooldownSeconds);
		return true;
	}

	/// <summary>Global gap between two ambient bubbles (ideas 7, 8 and 9).</summary>
	public static bool TryReserveAmbientLine()
	{
		return TryConsume(ref nextAmbientLineTime, MinAmbientGapSeconds);
	}

	// ----- Step 4: gang alert on witness testimony (sor.ai.temoignage) -----

	private static readonly Dictionary<int, float> temoignageNextAlert = new Dictionary<int, float>();

	private static bool TemoignageRateReady(int witnessId)
	{
		return TryConsumeFor(temoignageNextAlert, witnessId, TemoignageWitnessCooldown, 256);
	}

	/// <summary>
	/// Called when a direct witness of a crime becomes hostile (Relationships/Noise hooks).
	/// Alerts only nearby allies of the witness's gang (sight or hearing), once per
	/// witness cooldown; alerted allies never alert further (no chain). Uses the
	/// vanilla TattleOnAgent 30 s mark on each alerted ally. No allocation per frame.
	/// </summary>
	public static void TemoignageWitnessAlert(Agent witness, Agent criminal)
	{
		if (!Temoignage || witness == null || criminal == null)
		{
			return;
		}
		if (witness.dead || criminal.dead || witness == criminal)
		{
			return;
		}
		int witnessId = witness.GetInstanceID();
		if (!TemoignageRateReady(witnessId))
		{
			if (TraceTemoignage)
			{
				Debug.Log("[OfflineTemoignage] skip t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " witness=" + witness.agentName + "#" + witnessId + " criminal=" + criminal.agentName + " reason=cooldown");
			}
			return;
		}
		GameController gc = GameController.gameController;
		if (gc == null || gc.agentList == null)
		{
			return;
		}
		int alerted = 0;
		int candidates = 0;
		Vector3 witnessPos = witness.tr.position;
		List<Agent> list = gc.agentList;
		for (int i = 0; i < list.Count; i++)
		{
			Agent ally = list[i];
			if (ally == null || ally == witness || ally == criminal || ally.dead || ally.ghost)
			{
				continue;
			}
			bool sameGang = ally.gang != 0 && ally.gang == witness.gang;
			bool inGroup = witness.gangLeader && witness.gangMembers != null && witness.gangMembers.Contains(ally);
			if (!sameGang && !inGroup)
			{
				continue;
			}
			if (ally.hasEmployer)
			{
				continue;
			}
			candidates++;
			float dist = Vector2.Distance(ally.tr.position, witnessPos);
			bool los = dist <= TemoignageSightRange && (ally.movement.HasLOSPositionNormal(witnessPos) || ally.movement.HasLOSPosition360(witnessPos));
			bool hear = dist <= TemoignageHearRange;
			relStatus rel = ally.relationships.GetRelCode(criminal);
			bool already = rel == relStatus.Hostile;
			bool tattled = ally.tattledOnAgents.Contains(criminal);
			bool doAlert = (los || hear) && !already && !tattled;
			if (TraceTemoignage)
			{
				Debug.Log("[OfflineTemoignage] member t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " witness=" + witness.agentName + "#" + witnessId + " gang=" + witness.gang + " agent=" + ally.agentName + "#" + ally.GetInstanceID() + " dist=" + dist.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " los=" + (los ? "1" : "0") + " hear=" + (hear ? "1" : "0") + " rel=" + rel + " tattled=" + (tattled ? "1" : "0") + " alert=" + (doAlert ? "1" : "0"));
			}
			if (!doAlert)
			{
				continue;
			}
			ally.relationships.SetRel(criminal, "Hateful");
			ally.relationships.SetRelHate(criminal, 5);
			if (ally.gameObject.activeInHierarchy)
			{
				ally.TattleOnAgent(criminal);
			}
			alerted++;
			if (TraceTemoignage)
			{
				Debug.Log("[OfflineTemoignage] alert t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " witness=" + witness.agentName + "#" + witnessId + " agent=" + ally.agentName + "#" + ally.GetInstanceID() + " dist=" + dist.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " via=" + (los ? "sight" : "hear"));
			}
		}
		if (TraceTemoignage)
		{
			Debug.Log("[OfflineTemoignage] witness t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " witness=" + witness.agentName + "#" + witnessId + " gang=" + witness.gang + " criminal=" + criminal.agentName + " candidates=" + candidates + " alerted=" + alerted);
		}
	}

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

	/// <summary>Context category (idea 9): recent loud noise, class (metier_*), place, else calm.</summary>
	private static string AmbianceCategory(Agent agent)
	{
		if (Time.time - ambianceEventTime <= AmbianceEventWindow)
		{
			float ex = ambianceEventPos.x - agent.tr.position.x;
			float ey = ambianceEventPos.y - agent.tr.position.y;
			if (ex * ex + ey * ey <= AmbianceEventRange * AmbianceEventRange && GetLines("evenement_bruit") != null)
			{
				return "evenement_bruit";
			}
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
		GameController gc = GameController.gameController;
		if (gc != null && gc.tileInfo != null && gc.tileInfo.IsIndoors(agent.tr.position) && GetLines("lieu_interieur") != null)
		{
			return "lieu_interieur";
		}
		if (GetLines("lieu_exterieur") != null)
		{
			return "lieu_exterieur";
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
		if (!TryConsumeFor(ambianceMuteTrace, id, AmbianceMuteTraceInterval, 512))
		{
			return;
		}
		Debug.Log("[OfflineAmbiance] mute t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + id + " reason=" + reason + " goal=" + agent.mostRecentGoalCode + " inCombat=" + (agent.inCombat ? "1" : "0") + " state=" + AmbianceStateName(agent));
	}

	private static void AmbianceSay(Agent agent, string text, string kind, string category, relStatus rel, float d)
	{
		agent.Say(text);
		if (TraceTemoignage)
		{
			Debug.Log("[OfflineAmbiance] say t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + agent.GetInstanceID() + " kind=" + kind + " cat=" + category + " rel=" + rel + " d=" + d.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + " text=" + text);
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
		if (RatePending(ambianceNextPoll, id))
		{
			return;
		}
		if (ambianceNextPoll.Count > 512)
		{
			ambianceNextPoll.Clear();
			ambianceNextLine.Clear();
			ambianceGreetReady.Clear();
			ambianceGreetNext.Clear();
		}
		ambianceNextPoll[id] = Time.time + AmbiancePollInterval;
		float dx = pl.tr.position.x - agent.tr.position.x;
		float dy = pl.tr.position.y - agent.tr.position.y;
		float d2 = dx * dx + dy * dy;
		// a greeting becomes available again once the player went away
		if (!ambianceGreetReady.ContainsKey(id) || d2 > SalutationResetRange * SalutationResetRange)
		{
			ambianceGreetReady[id] = true;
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
		bool lineReady = RatePassed(ambianceNextLine, id);
		if (!ambianceNextLine.ContainsKey(id))
		{
			// first time this NPC is seen: random delay before its first line (no chorus at load)
			ambianceNextLine[id] = Time.time + UnityEngine.Random.Range(AmbianceMinDelay, AmbianceMaxDelay);
			lineReady = false;
		}
		float d = Mathf.Sqrt(d2);
		// idea 7: greeting when the player comes close, category from the relation to the player
		// (not tied to the ambient delay: immediate when in range, then 30 s cooldown per NPC)
		bool greetCooldown = RatePending(ambianceGreetNext, id);
		if (greet && !greetCooldown && d2 <= SalutationRange * SalutationRange && ambianceGreetReady[id])
		{
			relStatus rel = agent.relationships.GetRelCode(pl);
			string cat = SalutationCategory(rel);
			string text = PickLine(cat);
			if (text != null && TryReserveAmbientLine())
			{
				AmbianceSay(agent, text, "salutation", cat, rel, d);
				ambianceGreetReady[id] = false;
				ambianceGreetNext[id] = RateStamp(SalutationCooldown);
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
				ambianceNextLine[id] = RateStamp(UnityEngine.Random.Range(AmbianceMinDelay, AmbianceMaxDelay));
			}
		}
	}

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
				string opening = PickLine("bavardage_ouverture");
				string reply = PickLine("bavardage_reponse");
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
