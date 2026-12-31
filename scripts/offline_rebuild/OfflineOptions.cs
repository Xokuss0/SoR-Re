using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

/// <summary>
/// Optional performance/display/AI options menu (F1).
/// Defaults are identical to the original game: quality level untouched,
/// particles 100%, camera distance 1.0, AI ticks 100%, max FPS unlimited,
/// AI classique on (every optional AI/ambience behavior off).
/// Nothing is applied unless the player changes a value in the menu (or a
/// previously saved value exists in PlayerPrefs).
/// Settings live in PlayerPrefs (sor.options.* and sor.ai.*), never in .ssvsave.
/// </summary>
public class OfflineOptions : MonoBehaviour, IOfflineOverlayOwner
{
	public static OfflineOptions instance;
	public static bool Initialized;
	public static float CameraDistance = 1f;
	public static int AiTickDivisor = 1;
	public static float ParticleLimit = 1f;
	public static int MaxFps = 0;
	public static int QualityLevel = -1;
	public static int OriginalQualityLevel = -1;
	public static bool MobileProfileActive;

	// Hot-path A/B mask (SOR_HOTPATH): 0 = baseline, unset = all optimizations on.
	// Bits: 1 UpdateItem, 2 ItemLateUpdate, 4 AgentLateUpdate, 8 UpdateAnim,
	// 16 ObjectSprite highlight sync, 32 SoundHelper, 64 StatusEffects.
	// Mutable through SetHotPathMask so the measurement probe can alternate arms in one run.
	public static int HotPathMask = ReadHotPathMask();
	public static bool HotPathItems = (HotPathMask & 1) != 0;
	public static bool HotPathItemLate = (HotPathMask & 2) != 0;
	public static bool HotPathAgents = (HotPathMask & 4) != 0;
	public static bool HotPathAnim = (HotPathMask & 8) != 0;
	public static bool HotPathSprite = (HotPathMask & 16) != 0;
	public static bool HotPathSound = (HotPathMask & 32) != 0;
	public static bool HotPathStatus = (HotPathMask & 64) != 0;

	public const int HotPathAllMask = 127;

	public static void SetHotPathMask(int mask)
	{
		HotPathMask = mask;
		HotPathItems = (mask & 1) != 0;
		HotPathItemLate = (mask & 2) != 0;
		HotPathAgents = (mask & 4) != 0;
		HotPathAnim = (mask & 8) != 0;
		HotPathSprite = (mask & 16) != 0;
		HotPathSound = (mask & 32) != 0;
		HotPathStatus = (mask & 64) != 0;
	}

	private static int ReadHotPathMask()
	{
		string value = Environment.GetEnvironmentVariable("SOR_HOTPATH");
		if (string.IsNullOrEmpty(value))
		{
			return HotPathAllMask;
		}
		int parsed;
		if (!int.TryParse(value, out parsed))
		{
			return HotPathAllMask;
		}
		return parsed;
	}

	private const string PrefMobileProfile = "sor.options.mobileprofile";
	private const string PrefLighting = "sor.options.lighting";
	public static string LightingMode = "Full";
	private static readonly string[] LightingSteps = new string[] { "Full", "Med", "None" };
	private const int MobileProfileMaxFps = 60;
	private const int MobileProfileAiDivisor = 3;

	private const int PageDisplay = 0;
	private const int PageAi = 1;
	private const int PageAmbiance = 2;

	private static readonly string[] FeatureKeys = new string[]
	{
		OfflineAI.PrefCuriosite,
		OfflineAI.PrefCuriosity,
		OfflineAI.PrefLaisserPasser,
		OfflineAI.PrefYield,
		OfflineAI.PrefErrands,
		OfflineAI.PrefTemoignage,
		OfflineAI.PrefGangAlert,
		OfflineAI.PrefSalutations,
		OfflineAI.PrefGreetings,
		OfflineAI.PrefChatter,
		OfflineAI.PrefAmbiance,
		OfflineAI.PrefAmbient
	};

	private bool menuOpen;
	private bool openedFromSettings;
	private GameObject settingsTabButton;
	private MenuGUI settingsMenu;
	private readonly List<GameObject> settingsHiddenChildren = new List<GameObject>();
	private readonly List<bool> settingsHiddenStates = new List<bool>();
	private string settingsTabLabel = "";
	private int page;
	private bool qualityChanged;
	private float nextParticleScan;
	private OfflineOverlay optionsOverlay;
	private static readonly Dictionary<int, int> originalMaxParticles = new Dictionary<int, int>();
	private static GUIContent hintContent;
	private static GUIStyle hintStyle;
	private static GUIStyle titleStyle;
	private static GUIStyle headerStyle;
	private static GUIStyle smallStyle;
	private static GUIStyle smallWrapStyle;
	private static GUIStyle boxStyle;
	private static GUIStyle buttonStyle;
	private static GUIStyle buttonAccentStyle;
	private static Font cachedFont;
	private static Texture2D boxTex;
	private static Texture2D buttonTex;
	private static Texture2D buttonHoverTex;
	private static Texture2D buttonActiveTex;
	private static Texture2D accentTex;
	private static Texture2D accentHoverTex;
	private static Texture2D accentActiveTex;
	// HUD palette (sampled from the in-game HUD): dark panel, pale border, white text, health-bar yellow accent.
	private static readonly Color HudPanel = new Color(0.045f, 0.055f, 0.075f, 0.95f);
	private static readonly Color HudBorder = new Color(0.82f, 0.85f, 0.90f, 1f);
	private static readonly Color HudText = new Color(0.96f, 0.96f, 0.97f, 1f);
	private static readonly Color HudHint = new Color(0.72f, 0.76f, 0.83f, 1f);
	private static readonly Color HudAccent = new Color(0.97f, 0.79f, 0.18f, 1f);
	private static readonly Color HudAccentText = new Color(0.08f, 0.08f, 0.10f, 1f);
	private static readonly string[] ParticleSteps = new string[] { "25 %", "50 %", "75 %", "100 %" };
	private static readonly float[] ParticleValues = new float[] { 0.25f, 0.5f, 0.75f, 1f };
	private static readonly string[] CameraSteps = new string[] { "0.8x", "0.9x", "1.0x", "1.1x", "1.2x", "1.3x" };
	private static readonly float[] CameraValues = new float[] { 0.8f, 0.9f, 1f, 1.1f, 1.2f, 1.3f };
	private static readonly string[] AiSteps = new string[] { "33 %", "50 %", "100 %" };
	private static readonly int[] AiValues = new int[] { 3, 2, 1 };
	private static readonly string[] FpsSteps = new string[] { "30", "60", "120", "144", "240" };
	private static readonly int[] FpsValues = new int[] { 0, 30, 60, 120, 144, 240 };

	// Step label with the translated "(default)" suffix on the default step.
	private static string WithDefault(string label, bool isDefault)
	{
		return isDefault ? label + " (" + OfflineLang.T("default") + ")" : label;
	}

	private static string FpsStepLabel(int index)
	{
		return WithDefault(index == 0 ? OfflineLang.T("unlimited") : FpsSteps[index - 1], index == 0);
	}

	// Shared feature rows (title, hint, pref key): page IA shows all 7, page Ambiance repeats rows 5-7.
	private sealed class FeatureRow
	{
		public readonly string TitleKey;
		public readonly string HintKey;
		public readonly string Key;

		public FeatureRow(string titleKey, string hintKey, string key)
		{
			TitleKey = titleKey;
			HintKey = hintKey;
			Key = key;
		}
	}

	private const int AmbianceFeatureStart = 4;
	private static readonly FeatureRow[] FeatureRows = new FeatureRow[]
	{
		new FeatureRow("f1_title", "f1_hint", OfflineAI.PrefCuriosite),
		new FeatureRow("f2_title", "f2_hint", OfflineAI.PrefLaisserPasser),
		new FeatureRow("f3_title", "f3_hint", OfflineAI.PrefErrands),
		new FeatureRow("f4_title", "f4_hint", OfflineAI.PrefTemoignage),
		new FeatureRow("f5_title", "f5_hint", OfflineAI.PrefSalutations),
		new FeatureRow("f6_title", "f6_hint", OfflineAI.PrefChatter),
		new FeatureRow("f7_title", "f7_hint", OfflineAI.PrefAmbiance)
	};

	public static void Ensure()
	{
		if (instance != null)
		{
			return;
		}
		GameObject existing = GameObject.Find("OfflineOptions");
		if (existing == null)
		{
			existing = new GameObject("OfflineOptions");
		}
		UnityEngine.Object.DontDestroyOnLoad(existing);
		OfflineOptions comp = existing.GetComponent<OfflineOptions>();
		if (comp == null)
		{
			comp = existing.AddComponent<OfflineOptions>();
		}
		instance = comp;
	}

	private void Awake()
	{
		Load();
		try
		{
			GameObject overlayGo = new GameObject("OfflineOptionsOverlay");
			UnityEngine.Object.DontDestroyOnLoad(overlayGo);
			optionsOverlay = overlayGo.AddComponent<OfflineOverlay>();
			optionsOverlay.owner = this;
			optionsOverlay.enabled = true;
		}
		catch (Exception e)
		{
			UnityEngine.Debug.Log("[OfflineOptions] Overlay init failed: " + e.Message);
		}
	}

	private void Load()
	{
		if (Initialized)
		{
			return;
		}
		Initialized = true;
		string lightingPref = PlayerPrefs.GetString(PrefLighting, "");
		OriginalQualityLevel = QualitySettings.GetQualityLevel();
		// SOR_MOBILE_PROFILE=1 simulates a mobile platform on desktop: first launch applies and
		// saves the preset, later launches take the saved-prefs branch like a real mobile device.
		bool mobileProfile = Application.isMobilePlatform
			|| Application.platform == RuntimePlatform.Android
			|| Application.platform == RuntimePlatform.IPhonePlayer
			|| Environment.GetEnvironmentVariable("SOR_MOBILE_PROFILE") == "1";
		// Mobile default lighting is None (measured on device: 49.5 -> 59.9 FPS average,
		// 1 % low 25.5 -> 44.2, frame spike 33 -> 17 ms). An explicit F1 setting still wins.
		LightingMode = (lightingPref == "Med" || lightingPref == "None") ? lightingPref : ((lightingPref == "" && mobileProfile) ? "None" : "Full");
		if (mobileProfile && !PlayerPrefs.HasKey(PrefMobileProfile))
		{
			ApplyMobilePreset();
		}
		else
		{
			if (PlayerPrefs.HasKey("sor.options.quality"))
			{
				QualityLevel = Mathf.Clamp(PlayerPrefs.GetInt("sor.options.quality", OriginalQualityLevel), 0, QualitySettings.names.Length - 1);
				qualityChanged = true;
				QualitySettings.SetQualityLevel(QualityLevel, applyExpensiveChanges: true);
			}
			else
			{
				QualityLevel = OriginalQualityLevel;
				qualityChanged = false;
			}
			ParticleLimit = Mathf.Clamp01(PlayerPrefs.GetFloat("sor.options.particles", 1f));
			CameraDistance = Mathf.Clamp(PlayerPrefs.GetFloat("sor.options.camera", 1f), 0.5f, 2f);
			AiTickDivisor = Mathf.Clamp(PlayerPrefs.GetInt("sor.options.aiticks", 1), 1, 8);
			MaxFps = Mathf.Max(0, PlayerPrefs.GetInt("sor.options.maxfps", 0));
			if (mobileProfile)
			{
				MobileProfileActive = true;
				QualitySettings.vSyncCount = 0;
			}
			if (MaxFps > 0)
			{
				QualitySettings.vSyncCount = 0;
			}
			Application.targetFrameRate = MaxFps;
			if (ParticleLimit < 0.999f)
			{
				ApplyParticleLimit();
			}
		}
		try
		{
			OfflineAI.EnsureInitialized();
		}
		catch (Exception e)
		{
			UnityEngine.Debug.Log("[OfflineOptions] OfflineAI init failed: " + e.Message);
		}
		ApplyPerfFile();
		UnityEngine.Debug.Log("[OfflineOptions] defaults: quality=" + QualitySettings.names[OriginalQualityLevel] + " particles=100% camera=1.0 ai=100% fps=unlimited; current: quality=" + QualitySettings.names[Mathf.Clamp(QualityLevel, 0, QualitySettings.names.Length - 1)] + " particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "% camera=" + CameraDistance.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + " aiDiv=" + AiTickDivisor + " maxFps=" + MaxFps);
	}

	/// <summary>Lighting mode override: SOR_LIGHTING=Full|Med|None (env, bench) or the F1 setting
	/// sor.options.lighting (Med/None) replace the game lighting mode. Full = game default.</summary>
	public static string LightingOverride(string current)
	{
		string value = Environment.GetEnvironmentVariable("SOR_LIGHTING");
		if (!string.IsNullOrEmpty(value))
		{
			if (value == "Full" || value == "Med" || value == "None")
			{
				if (value != current)
				{
					UnityEngine.Debug.Log("[OfflineOptions] lighting override: " + current + " -> " + value + " (SOR_LIGHTING)");
				}
				return value;
			}
			UnityEngine.Debug.Log("[OfflineOptions] lighting override ignored (use Full, Med or None): " + value);
		}
		if (LightingMode == "Med" || LightingMode == "None")
		{
			if (LightingMode != current)
			{
				UnityEngine.Debug.Log("[OfflineOptions] lighting override: " + current + " -> " + LightingMode + " (F1 setting)");
			}
			return LightingMode;
		}
		return current;
	}

	/// <summary>Diagnostic overrides for on-device measurements (file perf.cfg in the data root:
	/// key=value lines, lighting=Full|Med|None, camera=0.5..2, particles=0.1..1, ai=1..8, fps=N,
	/// quality=index, vsync=0|1). Never saved; ignored when the file is absent.</summary>
	private void ApplyPerfFile()
	{
		try
		{
			string root = OfflineSaveStore.DataRoot;
			if (string.IsNullOrEmpty(root))
			{
				return;
			}
			string path = Path.Combine(root, "perf.cfg");
			if (!File.Exists(path))
			{
				return;
			}
			string[] lines = File.ReadAllText(path).Split('\n');
			for (int i = 0; i < lines.Length; i++)
			{
				string line = lines[i].Trim();
				if (line.Length == 0 || line.StartsWith("#"))
				{
					continue;
				}
				int eq = line.IndexOf('=');
				if (eq <= 0)
				{
					continue;
				}
				string key = line.Substring(0, eq).Trim().ToLowerInvariant();
				string val = line.Substring(eq + 1).Trim();
				float fv;
				int iv;
				switch (key)
				{
				case "lighting":
					if (val == "Full" || val == "Med" || val == "None")
					{
						LightingMode = val;
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg lighting=" + val);
					}
					break;
				case "camera":
					if (float.TryParse(val, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out fv))
					{
						CameraDistance = Mathf.Clamp(fv, 0.5f, 2f);
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg camera=" + CameraDistance.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture));
					}
					break;
				case "particles":
					if (float.TryParse(val, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out fv))
					{
						ParticleLimit = Mathf.Clamp(fv, 0.1f, 1f);
						ApplyParticleLimit();
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "%");
					}
					break;
				case "ai":
					if (int.TryParse(val, out iv))
					{
						AiTickDivisor = Mathf.Clamp(iv, 1, 8);
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg ai=" + AiTickDivisor);
					}
					break;
				case "fps":
					if (int.TryParse(val, out iv))
					{
						MaxFps = Mathf.Max(0, iv);
						if (MaxFps > 0)
						{
							QualitySettings.vSyncCount = 0;
						}
						Application.targetFrameRate = MaxFps;
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg fps=" + MaxFps);
					}
					break;
				case "quality":
					if (int.TryParse(val, out iv))
					{
						QualityLevel = Mathf.Clamp(iv, 0, QualitySettings.names.Length - 1);
						qualityChanged = true;
						QualitySettings.SetQualityLevel(QualityLevel, applyExpensiveChanges: true);
						if (MaxFps > 0 || MobileProfileActive)
						{
							QualitySettings.vSyncCount = 0;
						}
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg quality=" + QualitySettings.names[QualityLevel]);
					}
					break;
				case "vsync":
					if (int.TryParse(val, out iv))
					{
						QualitySettings.vSyncCount = Mathf.Clamp(iv, 0, 1);
						UnityEngine.Debug.Log("[OfflineOptions] perf.cfg vsync=" + QualitySettings.vSyncCount);
					}
					break;
				}
			}
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[OfflineOptions] perf.cfg failed: " + e.Message);
		}
	}

	public static bool ShouldSkipAi(Agent agent, int index)
	{
		int div = AiTickDivisor;
		if (div <= 1)
		{
			return false;
		}
		if (agent == null || agent.isPlayer > 0)
		{
			return false;
		}
		return (Time.frameCount + index) % div != 0;
	}

	/// <summary>Mobile preset: quality Fastest, 50% particles, AI on 3 frames, 60 FPS capped without vSync.</summary>
	private void ApplyMobilePreset()
	{
		QualityLevel = 0;
		qualityChanged = (QualityLevel != OriginalQualityLevel);
		QualitySettings.SetQualityLevel(QualityLevel, applyExpensiveChanges: true);
		QualitySettings.vSyncCount = 0;
		ParticleLimit = 0.5f;
		CameraDistance = 1f;
		AiTickDivisor = MobileProfileAiDivisor;
		MaxFps = MobileProfileMaxFps;
		MobileProfileActive = true;
		Application.targetFrameRate = MaxFps;
		ApplyParticleLimit();
		PlayerPrefs.SetInt(PrefMobileProfile, 1);
		LightingMode = "None";
		PlayerPrefs.SetString(PrefLighting, LightingMode);
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] mobile profile applied: quality=" + QualitySettings.names[QualityLevel]
			+ " particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "% camera=" + CameraDistance.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)
			+ " aiDiv=" + AiTickDivisor + " lighting=" + LightingMode + " vSync=" + QualitySettings.vSyncCount + " maxFps=" + MaxFps);
	}

	private void Save()
	{
		if (qualityChanged)
		{
			PlayerPrefs.SetInt("sor.options.quality", QualityLevel);
		}
		else
		{
			PlayerPrefs.DeleteKey("sor.options.quality");
		}
		PlayerPrefs.SetFloat("sor.options.particles", ParticleLimit);
		PlayerPrefs.SetFloat("sor.options.camera", CameraDistance);
		PlayerPrefs.SetInt("sor.options.aiticks", AiTickDivisor);
		PlayerPrefs.SetInt("sor.options.maxfps", MaxFps);
		PlayerPrefs.Save();
	}

	private void SetQuality(int q)
	{
		QualityLevel = Mathf.Clamp(q, 0, QualitySettings.names.Length - 1);
		qualityChanged = true;
		QualitySettings.SetQualityLevel(QualityLevel, applyExpensiveChanges: true);
		if (MaxFps > 0 || MobileProfileActive)
		{
			QualitySettings.vSyncCount = 0;
		}
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] quality=" + QualitySettings.names[QualityLevel]);
	}

	private void SetParticles(float v)
	{
		ParticleLimit = Mathf.Clamp(v, 0.1f, 1f);
		ApplyParticleLimit();
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "%");
	}

	private void SetCamera(float v)
	{
		CameraDistance = Mathf.Clamp(v, 0.5f, 2f);
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] camera=" + CameraDistance.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture));
	}

	private void SetAi(int div)
	{
		AiTickDivisor = Mathf.Clamp(div, 1, 8);
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] aiDiv=" + AiTickDivisor);
	}

	private void SetLighting(string mode)
	{
		LightingMode = mode;
		if (mode == "Full")
		{
			PlayerPrefs.DeleteKey(PrefLighting);
		}
		else
		{
			PlayerPrefs.SetString(PrefLighting, mode);
		}
		PlayerPrefs.Save();
		UnityEngine.Debug.Log("[OfflineOptions] lighting=" + mode + " (applied at next level)");
	}

	private void SetFps(int fps)
	{
		MaxFps = Mathf.Max(0, fps);
		if (MaxFps > 0)
		{
			QualitySettings.vSyncCount = 0;
		}
		Application.targetFrameRate = MaxFps;
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] maxFps=" + MaxFps);
	}

	private void ResetDefaults()
	{
		QualityLevel = OriginalQualityLevel;
		qualityChanged = true;
		QualitySettings.SetQualityLevel(QualityLevel, applyExpensiveChanges: true);
		ParticleLimit = 1f;
		CameraDistance = 1f;
		AiTickDivisor = 1;
		MaxFps = 0;
		MobileProfileActive = false;
		Application.targetFrameRate = 0;
		qualityChanged = false;
		LightingMode = "Full";
		PlayerPrefs.DeleteKey(PrefLighting);
		ApplyParticleLimit();
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] reset defaults");
	}

	// ----- AI / ambience settings (sor.ai.*, hot-applied, never in .ssvsave) -----

	private static bool FeatureStoredOn(string key)
	{
		if (OfflineAI.ClassicMode)
		{
			return false;
		}
		if (key == OfflineAI.PrefCuriosite && !PlayerPrefs.HasKey(key))
		{
			return PlayerPrefs.GetInt(OfflineAI.PrefCuriosity, 0) != 0;
		}
		if (key == OfflineAI.PrefTemoignage && !PlayerPrefs.HasKey(key))
		{
			return PlayerPrefs.GetInt(OfflineAI.PrefGangAlert, 0) != 0;
		}
		if (key == OfflineAI.PrefLaisserPasser && !PlayerPrefs.HasKey(key))
		{
			return PlayerPrefs.GetInt(OfflineAI.PrefYield, 0) != 0;
		}
		if (key == OfflineAI.PrefSalutations && !PlayerPrefs.HasKey(key))
		{
			return PlayerPrefs.GetInt(OfflineAI.PrefGreetings, 0) != 0;
		}
		if (key == OfflineAI.PrefAmbiance && !PlayerPrefs.HasKey(key))
		{
			return PlayerPrefs.GetInt(OfflineAI.PrefAmbient, 0) != 0;
		}
		return PlayerPrefs.GetInt(key, 0) != 0;
	}

	private void SaveAiAndReload()
	{
		PlayerPrefs.Save();
		OfflineAI.Reload();
	}

	private void SetFeature(string key, bool on)
	{
		if (on && OfflineAI.ClassicMode)
		{
			return;
		}
		PlayerPrefs.SetInt(key, on ? 1 : 0);
		if (key == OfflineAI.PrefCuriosite)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefCuriosity, on ? 1 : 0);
		}
		if (key == OfflineAI.PrefTemoignage)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefGangAlert, on ? 1 : 0);
		}
		if (key == OfflineAI.PrefLaisserPasser)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefYield, on ? 1 : 0);
		}
		if (key == OfflineAI.PrefSalutations)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefGreetings, on ? 1 : 0);
		}
		if (key == OfflineAI.PrefAmbiance)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefAmbient, on ? 1 : 0);
		}
		SaveAiAndReload();
		UnityEngine.Debug.Log("[OfflineOptions] " + key + "=" + (on ? 1 : 0));
	}

	/// <summary>"IA classique" (on): every AI/ambience switch is stored off and the game runs its original code.</summary>
	private void SetClassic(bool on)
	{
		if (on)
		{
			PlayerPrefs.SetInt(OfflineAI.PrefClassic, 1);
			for (int i = 0; i < FeatureKeys.Length; i++)
			{
				PlayerPrefs.SetInt(FeatureKeys[i], 0);
			}
		}
		else
		{
			PlayerPrefs.SetInt(OfflineAI.PrefClassic, 0);
		}
		SaveAiAndReload();
		UnityEngine.Debug.Log("[OfflineOptions] ai.classic=" + (on ? 1 : 0) + (on ? " (tous les interrupteurs IA a 0)" : ""));
	}

	private void ApplyParticleLimit()
	{
		ParticleSystem[] systems = UnityEngine.Object.FindObjectsOfType<ParticleSystem>();
		for (int i = 0; i < systems.Length; i++)
		{
			ParticleSystem ps = systems[i];
			if (ps == null)
			{
				continue;
			}
			int id = ps.GetInstanceID();
			int orig;
			if (!originalMaxParticles.TryGetValue(id, out orig))
			{
				ParticleSystem.MainModule main0 = ps.main;
				orig = main0.maxParticles;
				originalMaxParticles[id] = orig;
			}
			int target = ParticleLimit >= 0.999f ? orig : Mathf.Max(1, Mathf.RoundToInt(orig * ParticleLimit));
			ParticleSystem.MainModule main = ps.main;
			if (main.maxParticles != target)
			{
				main.maxParticles = target;
			}
		}
	}

	private static int IndexOfString(string[] a, string v)
	{
		for (int i = 0; i < a.Length; i++)
		{
			if (a[i] == v)
			{
				return i;
			}
		}
		return 0;
	}

	private static int IndexOfFloat(float[] a, float v)
	{
		int best = 0;
		float bd = float.MaxValue;
		for (int i = 0; i < a.Length; i++)
		{
			float d = Mathf.Abs(a[i] - v);
			if (d < bd)
			{
				bd = d;
				best = i;
			}
		}
		return best;
	}

	private static int IndexOfInt(int[] a, int v)
	{
		int best = 0;
		int bd = int.MaxValue;
		for (int i = 0; i < a.Length; i++)
		{
			int d = Mathf.Abs(a[i] - v);
			if (d < bd)
			{
				bd = d;
				best = i;
			}
		}
		return best;
	}

	private void Update()
	{
		EnsureSettingsTab();
		if (!menuOpen && ParticleLimit < 0.999f && Time.unscaledTime >= nextParticleScan)
		{
			nextParticleScan = Time.unscaledTime + 3f;
			ApplyParticleLimit();
		}
		// The game closed its Settings screen (Done, Escape, language change...) while our tab was open.
		if (menuOpen && openedFromSettings && settingsMenu != null && (settingsMenu.settings == null || !settingsMenu.settings.activeSelf))
		{
			RestoreSettingsChildren();
			openedFromSettings = false;
			menuOpen = false;
			UnityEngine.Debug.Log("[OfflineOptions] settings tab closed by game");
		}
		if (optionsOverlay != null)
		{
			bool needOverlay = menuOpen;
			if (optionsOverlay.enabled != needOverlay)
			{
				optionsOverlay.enabled = needOverlay;
			}
		}
	}

	// ----- New tab in the game Settings screen (no F1 key: the overlay opens from that tab) -----

	private void EnsureSettingsTab()
	{
		GameController gc = GameController.gameController;
		if (gc == null || gc.menuGUI == null)
		{
			return;
		}
		if (settingsTabButton != null)
		{
			UpdateSettingsTabLabel(gc);
			return;
		}
		MenuGUI menu = gc.menuGUI;
		if (menu.settingsContent == null)
		{
			return;
		}
		Transform content = menu.settingsContent.transform;
		Transform existing = content.Find("OfflineButton");
		if (existing != null)
		{
			settingsTabButton = existing.gameObject;
			settingsMenu = menu;
			UpdateSettingsTabLabel(gc);
			return;
		}
		Transform template = content.Find("LanguagesButton");
		if (template == null)
		{
			template = content.Find("AudioButton");
		}
		if (template == null)
		{
			template = content.Find("DoneButtonSettings");
		}
		if (template == null)
		{
			return;
		}
		GameObject clone = UnityEngine.Object.Instantiate(template.gameObject, content);
		clone.name = "OfflineButton";
		// New row at the last position (where Done was), Done moved one 80 px row down (still inside the 640 px content).
		Transform done = content.Find("DoneButtonSettings");
		float spacing = 80f;
		if (done != null)
		{
			float doneY = ((RectTransform)done).anchoredPosition.y;
			RectTransform cloneRect = clone.GetComponent<RectTransform>();
			if (cloneRect != null)
			{
				cloneRect.anchoredPosition = new Vector2(cloneRect.anchoredPosition.x, doneY);
			}
			RectTransform doneRect = done.GetComponent<RectTransform>();
			if (doneRect != null)
			{
				doneRect.anchoredPosition = new Vector2(doneRect.anchoredPosition.x, doneY - spacing);
			}
		}
		UnityEngine.UI.Button button = clone.GetComponent<UnityEngine.UI.Button>();
		if (button != null)
		{
			button.onClick = new UnityEngine.UI.Button.ButtonClickedEvent();
			button.onClick.AddListener(OnSettingsTabClicked);
		}
		settingsTabButton = clone;
		settingsMenu = menu;
		UpdateSettingsTabLabel(gc);
		UnityEngine.Debug.Log("[OfflineOptions] settings tab added (OfflineButton)");
	}

	private void UpdateSettingsTabLabel(GameController gc)
	{
		if (settingsTabButton == null)
		{
			return;
		}
		string label = OfflineLang.T("settings_tab");
		Transform textT = settingsTabButton.transform.Find("Text");
		if (textT == null)
		{
			return;
		}
		UnityEngine.UI.Text text = textT.GetComponent<UnityEngine.UI.Text>();
		if (text == null)
		{
			return;
		}
		// The game's MenuButtonHelper.SetupText3 fills unknown button names with an "E_<name>"
		// placeholder (once, at start and on language change): force our label back every frame.
		if (text.text != label)
		{
			text.text = label;
			settingsTabLabel = label;
		}
		if (settingsTabLabel == label)
		{
			Font want = OfflineLang.MenuFont(gc, text.font);
			if (want != null && text.font != want)
			{
				text.font = want;
			}
		}
	}

	/// <summary>Called by the cloned Settings button onClick (mouse click on "Offline options").</summary>
	private void OnSettingsTabClicked()
	{
		OpenSettingsOverlay();
	}

	/// <summary>Called by MenuGUI.SelectButton (case "OfflineButton", keyboard/gamepad UISubmit).</summary>
	public static void PressedSettingsTab()
	{
		if (instance != null)
		{
			instance.OpenSettingsOverlay();
		}
	}

	public void OpenSettingsOverlay()
	{
		GameController gc = GameController.gameController;
		if (gc == null || gc.menuGUI == null || gc.menuGUI.settings == null)
		{
			return;
		}
		if (menuOpen && openedFromSettings)
		{
			return;
		}
		settingsMenu = gc.menuGUI;
		HideSettingsChildren(settingsMenu.settings.transform);
		menuOpen = true;
		openedFromSettings = true;
		page = PageDisplay;
		if (gc.audioHandler != null && gc.playerAgent != null)
		{
			try
			{
				gc.audioHandler.PlayMust(gc.playerAgent, "OpenMenu");
			}
			catch
			{
			}
		}
		UnityEngine.Debug.Log("[OfflineOptions] settings tab opened");
	}

	/// <summary>Hides the game Settings panel children (keeps "SettingsBackground" as a click blocker); the
	/// Settings object stays active so the game Escape/Done logic closes it normally.</summary>
	private void HideSettingsChildren(Transform settingsRoot)
	{
		settingsHiddenChildren.Clear();
		settingsHiddenStates.Clear();
		for (int i = 0; i < settingsRoot.childCount; i++)
		{
			Transform child = settingsRoot.GetChild(i);
			if (child == null || child.name == "SettingsBackground")
			{
				continue;
			}
			settingsHiddenChildren.Add(child.gameObject);
			settingsHiddenStates.Add(child.gameObject.activeSelf);
			child.gameObject.SetActive(false);
		}
	}

	private void RestoreSettingsChildren()
	{
		for (int i = 0; i < settingsHiddenChildren.Count; i++)
		{
			if (settingsHiddenChildren[i] != null)
			{
				settingsHiddenChildren[i].SetActive(settingsHiddenStates[i]);
			}
		}
		settingsHiddenChildren.Clear();
		settingsHiddenStates.Clear();
	}

	private void CloseOverlay()
	{
		if (openedFromSettings)
		{
			RestoreSettingsChildren();
			openedFromSettings = false;
			menuOpen = false;
			if (settingsMenu != null && settingsMenu.settings != null && settingsMenu.settings.activeSelf && settingsTabButton != null)
			{
				UnityEngine.UI.Selectable sel = settingsTabButton.GetComponent<UnityEngine.UI.Selectable>();
				if (sel != null)
				{
					if (settingsMenu.curSelected != null)
					{
						MenuButtonHelper helper = settingsMenu.curSelected.GetComponent<MenuButtonHelper>();
						if (helper != null)
						{
							helper.mouseEnteredSlot = false;
						}
					}
					settingsMenu.curSelected = sel;
				}
			}
			UnityEngine.Debug.Log("[OfflineOptions] settings tab closed");
			return;
		}
		menuOpen = false;
	}

	private string CloseLabel()
	{
		return OfflineLang.T(openedFromSettings ? "back" : "close");
	}

	private static Font GameFont()
	{
		GameController gc = GameController.gameController;
		Font baseFont = null;
		if (gc != null)
		{
			if (gc.munroFont != null)
			{
				baseFont = gc.munroFont;
			}
			else if (gc.joystixFont != null)
			{
				baseFont = gc.joystixFont;
			}
		}
		if (baseFont == null && GUI.skin != null)
		{
			baseFont = GUI.skin.font;
		}
		return OfflineLang.MenuFont(gc, baseFont);
	}

	private static Texture2D MakeSkinTexture(Color fill, Color border)
	{
		Texture2D tex = new Texture2D(4, 4, TextureFormat.RGBA32, false);
		tex.hideFlags = HideFlags.HideAndDontSave;
		tex.filterMode = FilterMode.Point;
		tex.wrapMode = TextureWrapMode.Clamp;
		for (int y = 0; y < 4; y++)
		{
			for (int x = 0; x < 4; x++)
			{
				bool edge = x == 0 || y == 0 || x == 3 || y == 3;
				tex.SetPixel(x, y, edge ? border : fill);
			}
		}
		tex.Apply();
		return tex;
	}

	private static GUIStyle MakeHudButton(Texture2D normal, Texture2D hover, Texture2D active, Color textColor, Font font, int size)
	{
		GUIStyle style = new GUIStyle();
		style.font = font;
		style.fontSize = size;
		style.alignment = TextAnchor.MiddleCenter;
		style.normal.background = normal;
		style.normal.textColor = textColor;
		style.hover.background = hover;
		style.hover.textColor = textColor;
		style.active.background = active;
		style.active.textColor = textColor;
		style.focused.background = normal;
		style.focused.textColor = textColor;
		style.border = new RectOffset(1, 1, 1, 1);
		style.padding = new RectOffset(2, 2, 2, 2);
		return style;
	}

	private static GUIStyle MakeHudLabel(Font font, int size, Color color, TextAnchor anchor)
	{
		GUIStyle style = new GUIStyle();
		style.font = font;
		style.fontSize = size;
		style.alignment = anchor;
		style.normal.textColor = color;
		style.clipping = TextClipping.Clip;
		style.wordWrap = false;
		return style;
	}

	private static void EnsureStyles()
	{
		Font font = GameFont();
		if (hintContent == null)
		{
			hintContent = new GUIContent("");
		}
		hintContent.text = OfflineLang.T("hint");
		if (titleStyle != null && cachedFont == font)
		{
			return;
		}
		// First call or the game font became available/changed: (re)build the HUD-like skin once.
		cachedFont = font;
		if (boxTex == null)
		{
			boxTex = MakeSkinTexture(HudPanel, HudBorder);
			buttonTex = MakeSkinTexture(new Color(0.13f, 0.15f, 0.19f, 0.96f), new Color(0.72f, 0.76f, 0.82f, 1f));
			buttonHoverTex = MakeSkinTexture(new Color(0.19f, 0.22f, 0.28f, 0.98f), new Color(0.90f, 0.93f, 0.97f, 1f));
			buttonActiveTex = MakeSkinTexture(new Color(0.26f, 0.30f, 0.38f, 1f), new Color(0.95f, 0.97f, 1f, 1f));
			accentTex = MakeSkinTexture(HudAccent, new Color(1f, 0.93f, 0.70f, 1f));
			accentHoverTex = MakeSkinTexture(new Color(1f, 0.86f, 0.30f, 1f), new Color(1f, 0.97f, 0.85f, 1f));
			accentActiveTex = MakeSkinTexture(new Color(0.85f, 0.68f, 0.10f, 1f), new Color(1f, 0.93f, 0.70f, 1f));
		}
		boxStyle = new GUIStyle();
		boxStyle.normal.background = boxTex;
		boxStyle.border = new RectOffset(1, 1, 1, 1);
		boxStyle.padding = new RectOffset(0, 0, 0, 0);
		titleStyle = MakeHudLabel(font, 13, HudText, TextAnchor.MiddleLeft);
		headerStyle = MakeHudLabel(font, 15, HudAccent, TextAnchor.MiddleCenter);
		hintStyle = MakeHudLabel(font, 10, new Color(HudAccent.r, HudAccent.g, HudAccent.b, 0.85f), TextAnchor.MiddleLeft);
		smallStyle = MakeHudLabel(font, 10, HudHint, TextAnchor.MiddleLeft);
		smallWrapStyle = MakeHudLabel(font, 10, HudHint, TextAnchor.UpperLeft);
		smallWrapStyle.wordWrap = true;
		buttonStyle = MakeHudButton(buttonTex, buttonHoverTex, buttonActiveTex, HudText, font, 12);
		buttonAccentStyle = MakeHudButton(accentTex, accentHoverTex, accentActiveTex, HudAccentText, font, 12);
	}

	private static bool DrawButton(Rect rect, string text, bool accent = false)
	{
		return GUI.Button(rect, text, accent ? buttonAccentStyle : buttonStyle);
	}

	private void DrawTab(float x, float y, float width, string label, int index)
	{
		if (DrawButton(new Rect(x, y, width, 28f), label, page == index))
		{
			page = index;
		}
	}

	private void DrawFeatureRow(float x, float w, float cy, string titleKey, string hintKey, string key)
	{
		bool on = FeatureStoredOn(key);
		GUI.Label(new Rect(x + 24f, cy, w - 190f, 20f), OfflineLang.T(titleKey), titleStyle);
		GUI.Label(new Rect(x + 24f, cy + 18f, w - 190f, 16f), OfflineLang.T(hintKey), smallStyle);
		if (DrawButton(new Rect(x + w - 140f, cy + 3f, 96f, 26f), OfflineLang.T(on ? "yes" : "no"), on))
		{
			SetFeature(key, !on);
		}
	}

	private void DrawClassicRow(float x, float w, float cy)
	{
		bool classic = OfflineAI.ClassicMode;
		GUI.Label(new Rect(x + 24f, cy, w - 190f, 20f), OfflineLang.T("classic_title"), titleStyle);
		GUI.Label(new Rect(x + 24f, cy + 18f, w - 190f, 16f), OfflineLang.T("classic_hint"), smallStyle);
		if (DrawButton(new Rect(x + w - 140f, cy + 3f, 96f, 26f), OfflineLang.T(classic ? "yes" : "no"), classic))
		{
			SetClassic(!classic);
		}
	}

	private void DrawDisplayPage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		string[] qnames = QualitySettings.names;
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("quality") + ": " + qnames[Mathf.Clamp(QualityLevel, 0, qnames.Length - 1)] + "   (" + OfflineLang.T("default") + ": " + qnames[Mathf.Clamp(OriginalQualityLevel, 0, qnames.Length - 1)] + ")", titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetQuality(QualityLevel - 1);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetQuality(QualityLevel + 1);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("quality_hint"), smallStyle);
		cy += 34f;

		int li = IndexOfString(LightingSteps, LightingMode);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("lighting") + ": " + WithDefault(LightingSteps[li], li == 0), titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetLighting(LightingSteps[(li + LightingSteps.Length - 1) % LightingSteps.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetLighting(LightingSteps[(li + 1) % LightingSteps.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("lighting_hint"), smallStyle);
		cy += 34f;

		int pi = IndexOfFloat(ParticleValues, ParticleLimit);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("particles") + ": " + WithDefault(ParticleSteps[pi], pi == ParticleSteps.Length - 1), titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetParticles(ParticleValues[(pi + ParticleValues.Length - 1) % ParticleValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetParticles(ParticleValues[(pi + 1) % ParticleValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("particles_hint"), smallStyle);
		cy += 34f;

		int ci = IndexOfFloat(CameraValues, CameraDistance);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("camera") + ": " + WithDefault(CameraSteps[ci], ci == 2), titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetCamera(CameraValues[(ci + CameraValues.Length - 1) % CameraValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetCamera(CameraValues[(ci + 1) % CameraValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("camera_hint"), smallStyle);
		cy += 34f;

		int ai = IndexOfInt(AiValues, AiTickDivisor);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("aiticks") + ": " + WithDefault(AiSteps[ai], ai == AiSteps.Length - 1), titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetAi(AiValues[(ai + AiValues.Length - 1) % AiValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetAi(AiValues[(ai + 1) % AiValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("aiticks_hint"), smallStyle);
		cy += 34f;

		int fi = IndexOfInt(FpsValues, MaxFps);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("maxfps") + ": " + FpsStepLabel(fi), titleStyle);
		cy += 22f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetFps(FpsValues[(fi + FpsValues.Length - 1) % FpsValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetFps(FpsValues[(fi + 1) % FpsValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), OfflineLang.T("maxfps_hint"), smallStyle);
		cy += 44f;

		if (DrawButton(new Rect(x + 24f, cy, 160f, 30f), OfflineLang.T("defaults_btn")))
		{
			ResetDefaults();
		}
		if (DrawButton(new Rect(x + 192f, cy, 210f, 30f), OfflineLang.T("mobile_btn")))
		{
			ApplyMobilePreset();
		}
		if (DrawButton(new Rect(x + w - 144f, cy, 120f, 30f), CloseLabel()))
		{
			CloseOverlay();
		}
		GUI.Label(new Rect(x + 24f, cy + 32f, w - 48f, 18f), OfflineLang.T("display_footer"), smallStyle);
	}

	private void DrawAiPage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		for (int i = 0; i < FeatureRows.Length; i++)
		{
			DrawFeatureRow(x, w, cy, FeatureRows[i].TitleKey, FeatureRows[i].HintKey, FeatureRows[i].Key);
			cy += 40f;
		}
		DrawClassicRow(x, w, cy);

		float by = y + h - 60f;
		if (DrawButton(new Rect(x + 24f, by, 190f, 30f), OfflineLang.T("classic_btn")))
		{
			SetClassic(true);
		}
		GUI.Label(new Rect(x + 226f, by + 7f, 200f, 20f), OfflineLang.T("prefs_note"), smallStyle);
		if (DrawButton(new Rect(x + w - 144f, by, 120f, 30f), CloseLabel()))
		{
			CloseOverlay();
		}
	}

	private void DrawAmbiancePage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		for (int i = AmbianceFeatureStart; i < FeatureRows.Length; i++)
		{
			DrawFeatureRow(x, w, cy, FeatureRows[i].TitleKey, FeatureRows[i].HintKey, FeatureRows[i].Key);
			cy += 40f;
		}
		cy += 4f;

		OfflineAI.EnsureTextsLoaded();
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), OfflineLang.T("amb_texts") + OfflineAI.TextRelativePath, titleStyle);
		cy += 24f;
		string status;
		if (OfflineAI.TextsAvailable)
		{
			status = OfflineLang.Arg(OfflineLang.Arg(OfflineLang.T("amb_loaded"), OfflineAI.CurrentLanguageLineCount), OfflineAI.TextCategoryCount);
		}
		else
		{
			status = OfflineLang.T("amb_missing");
		}
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), status, smallStyle);
		cy += 20f;
		if (OfflineAI.TextCategoryCount > 0)
		{
			GUI.Label(new Rect(x + 24f, cy, w - 48f, 34f), OfflineLang.T("amb_categories") + OfflineAI.TextCategorySummary, smallWrapStyle);
		}
		cy += 36f;
		if (DrawButton(new Rect(x + 24f, cy, 190f, 30f), OfflineLang.T("amb_reload_btn")))
		{
			OfflineAI.ReloadTexts();
			UnityEngine.Debug.Log("[OfflineOptions] textes recharges");
		}
		GUI.Label(new Rect(x + 226f, cy + 7f, w - 250f, 20f), OfflineLang.T("amb_reload_hint"), smallStyle);
		GUI.Label(new Rect(x + 24f, cy + 42f, w - 48f, 20f), OfflineLang.T("amb_note"), smallStyle);

		if (DrawButton(new Rect(x + w - 144f, y + h - 60f, 120f, 30f), CloseLabel()))
		{
			CloseOverlay();
		}
	}

	public void DrawOverlayGUI()
	{
		EnsureStyles();
		if (!menuOpen)
		{
			return;
		}
		float w = 640f;
		float h = 464f;
		float x = (Screen.width - w) * 0.5f;
		float y = (Screen.height - h) * 0.5f;
		GUI.Box(new Rect(x, y, w, h), GUIContent.none, boxStyle);
		GUI.Label(new Rect(x + 16f, y + 6f, w - 32f, 20f), OfflineLang.T("header"), headerStyle);
		DrawTab(x + 24f, y + 30f, 150f, OfflineLang.T("tab_display"), PageDisplay);
		DrawTab(x + 182f, y + 30f, 150f, OfflineLang.T("tab_ai"), PageAi);
		DrawTab(x + 340f, y + 30f, 150f, OfflineLang.T("tab_ambiance"), PageAmbiance);

		if (page == PageAi)
		{
			DrawAiPage(x, y, w, h);
		}
		else if (page == PageAmbiance)
		{
			DrawAmbiancePage(x, y, w, h);
		}
		else
		{
			DrawDisplayPage(x, y, w, h);
		}
	}
}
