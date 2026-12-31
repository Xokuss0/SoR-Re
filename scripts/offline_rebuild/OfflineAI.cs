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
public static partial class OfflineAI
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
	public const float MinAmbientGapSeconds = 15f;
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
	public const float SalutationCooldown = 60f;
	public const float AmbianceRange = 9f;
	public const float AmbianceMinDelay = 40f;
	public const float AmbianceMaxDelay = 90f;
	public const float AmbiancePollInterval = 0.25f;
	public const float AmbianceEventWindow = 12f;
	public const float AmbianceEventRange = 10f;
	// Outdoor mood (idea 9, ambiance_alerte / ambiance_ville / ambiance_calme): other NPCs within 7 u.
	// Danger = one of them in combat or Battle/Flee, or the speaker is hostile/annoyed toward the player;
	// busy = at least 4 neighbours; calm = at most 1 neighbour; 2-3 neighbours = lieu_exterieur.
	public const float AmbianceContextRange = 7f;
	public const int AmbianceCityMinNeighbors = 4;
	public const int AmbianceCalmMaxNeighbors = 1;
	// Step 7 "Bavardages entre voisins" tuning (used by ChatterTick).
	public const float ChatterPairRange = 3f;
	public const float ChatterMinDelay = 35f;
	public const float ChatterMaxDelay = 80f;
	public const float ChatterCooldown = 120f;
	public const float ChatterPollInterval = 0.25f;
	public const float ChatterReplyDelay = 1.2f;
	public const float ChatterGlobalGap = 22f;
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
	// One per-NPC state record replaces the former five ambiance dictionaries (poll, line, greet-ready,
	// greet cooldown, mute-trace throttle); one lookup per NPC tick instead of five.
	private static readonly Dictionary<int, AmbianceState> ambianceStates = new Dictionary<int, AmbianceState>();
	private static float ambianceEventTime = -999f;
	private static Vector3 ambianceEventPos;
	// Trace only (SOR_AI_TRACE=1): context of the last AmbianceCategory call (in/out, neighbours, danger).
	private static string ambianceDebugCtx = "-";

	private static bool textsInitialized;
	private static string textLangLogged = "";
	private static bool textsAvailable;
	private static int textLineCount;
	private static int textLangLineCount;
	private static int textCategoryCount;
	private static string textCategorySummary = "";
	private static List<string> textBaseCategories = new List<string>();
	private static Dictionary<string, string[]> textLines = new Dictionary<string, string[]>();
	private static System.Random textRandom = new System.Random(Environment.TickCount);
	private static readonly Dictionary<string, List<int>> textBags = new Dictionary<string, List<int>>();
	private static readonly Dictionary<string, int> textLastIndex = new Dictionary<string, int>();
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

	/// <summary>Lines available for the current game language (its own lines, else the default English ones).</summary>
	public static int CurrentLanguageLineCount
	{
		get
		{
			EnsureTextsLoaded();
			string lang = OfflineLang.Code();
			if (lang == OfflineLang.DefaultCode)
			{
				return textLineCount;
			}
			int total = 0;
			for (int i = 0; i < textBaseCategories.Count; i++)
			{
				string cat = textBaseCategories[i];
				string[] own;
				if (textLines.TryGetValue(cat + "@" + lang, out own))
				{
					total += own.Length;
				}
				else if (textLines.TryGetValue(cat, out own))
				{
					total += own.Length;
				}
			}
			return total;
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
	/// Loads "categorie|texte" (default = English) and "categorie@langue|texte" lines
	/// (langue in english, french, german, spanish, brazilian, russian, schinese, koreana).
	/// A missing or unreadable file is not an error: every lookup simply returns no text
	/// and the game continues.
	/// </summary>
	public static void ReloadTexts()
	{
		textsInitialized = true;
		textsAvailable = false;
		textLineCount = 0;
		textLangLineCount = 0;
		textCategoryCount = 0;
		textCategorySummary = "";
		textLangLogged = "";
		textLines.Clear();
		textBaseCategories.Clear();
		textBags.Clear();
		textLastIndex.Clear();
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
				string rawCategory = line.Substring(0, sep).Trim();
				string text = line.Substring(sep + 1).Trim();
				if (rawCategory.Length == 0 || text.Length == 0)
				{
					continue;
				}
				string category = rawCategory;
				string lang = null;
				int at = rawCategory.IndexOf('@');
				if (at > 0 && at < rawCategory.Length - 1)
				{
					category = rawCategory.Substring(0, at).Trim();
					lang = OfflineLang.Normalize(rawCategory.Substring(at + 1).Trim());
				}
				if (category.Length == 0)
				{
					continue;
				}
				bool isDefault = lang == null || lang == OfflineLang.DefaultCode;
				string key = isDefault ? category : category + "@" + lang;
				List<string> list;
				if (!temp.TryGetValue(key, out list))
				{
					list = new List<string>();
					temp[key] = list;
				}
				list.Add(text);
				textLangLineCount++;
				if (isDefault)
				{
					textLineCount++;
				}
			}
			List<string> names = new List<string>(temp.Keys);
			names.Sort(StringComparer.Ordinal);
			StringBuilder summary = new StringBuilder();
			textBaseCategories.Clear();
			for (int i = 0; i < names.Count; i++)
			{
				string name = names[i];
				textLines[name] = temp[name].ToArray();
				if (name.IndexOf('@') >= 0)
				{
					continue;
				}
				textBaseCategories.Add(name);
				if (textBaseCategories.Count > 1)
				{
					summary.Append(", ");
				}
				summary.Append(name);
			}
			textCategoryCount = textBaseCategories.Count;
			textCategorySummary = summary.ToString();
			textsAvailable = textCategoryCount > 0 && textLangLineCount > 0;
			Debug.Log("[OfflineAI] textes: " + textLineCount + " repliques, " + textCategoryCount + " categories (" + TextRelativePath + ")" + (textsAvailable ? "" : " - aucune replique valide") + " total=" + textLangLineCount);
		}
		catch (Exception e)
		{
			textsAvailable = false;
			textLineCount = 0;
			textLangLineCount = 0;
			textCategoryCount = 0;
			textCategorySummary = "";
			textLines.Clear();
			textBaseCategories.Clear();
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
		string lang = OfflineLang.Code();
		if (lang != textLangLogged)
		{
			textLangLogged = lang;
			Debug.Log("[OfflineAI] langue active=" + lang + " lignes=" + CurrentLanguageLineCount);
		}
		if (lang != OfflineLang.DefaultCode && textLines.TryGetValue(category + "@" + lang, out lines))
		{
			return lines;
		}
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
		// Shuffle bag: every line of the category is used once before any line repeats.
		List<int> bag;
		if (!textBags.TryGetValue(category, out bag) || bag == null || bag.Count == 0)
		{
			int count = lines.Length;
			bag = new List<int>(count);
			for (int i = 0; i < count; i++)
			{
				bag.Add(i);
			}
			int last;
			if (textLastIndex.TryGetValue(category, out last) && last >= 0 && last < count && count > 1)
			{
				int lastPos = bag.IndexOf(last);
				if (lastPos >= 0)
				{
					bag.RemoveAt(lastPos);
				}
			}
			textBags[category] = bag;
		}
		int idx = bag[bag.Count - 1];
		int pos = textRandom.Next(bag.Count);
		idx = bag[pos];
		bag[pos] = bag[bag.Count - 1];
		bag.RemoveAt(bag.Count - 1);
		if (idx < 0 || idx >= lines.Length)
		{
			return lines[textRandom.Next(lines.Length)];
		}
		textLastIndex[category] = idx;
		return lines[idx];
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

}
