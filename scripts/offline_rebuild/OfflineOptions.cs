using System;
using System.Collections.Generic;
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
	private static readonly string[] ParticleSteps = new string[] { "25 %", "50 %", "75 %", "100 % (defaut)" };
	private static readonly float[] ParticleValues = new float[] { 0.25f, 0.5f, 0.75f, 1f };
	private static readonly string[] CameraSteps = new string[] { "0.8x", "0.9x", "1.0x (defaut)", "1.1x", "1.2x", "1.3x" };
	private static readonly float[] CameraValues = new float[] { 0.8f, 0.9f, 1f, 1.1f, 1.2f, 1.3f };
	private static readonly string[] AiSteps = new string[] { "33 %", "50 %", "100 % (defaut)" };
	private static readonly int[] AiValues = new int[] { 3, 2, 1 };
	private static readonly string[] FpsSteps = new string[] { "Illimite (defaut)", "30", "60", "120", "144", "240" };
	private static readonly int[] FpsValues = new int[] { 0, 30, 60, 120, 144, 240 };

	// Shared feature rows (title, hint, pref key): page IA shows all 7, page Ambiance repeats rows 5-7.
	private sealed class FeatureRow
	{
		public readonly string Title;
		public readonly string Hint;
		public readonly string Key;

		public FeatureRow(string title, string hint, string key)
		{
			Title = title;
			Hint = hint;
			Key = key;
		}
	}

	private const int AmbianceFeatureStart = 4;
	private static readonly FeatureRow[] FeatureRows = new FeatureRow[]
	{
		new FeatureRow("1. Curiosite prudente", "S'arrete a distance, regarde le bruit, avance seulement s'il voit.", OfflineAI.PrefCuriosite),
		new FeatureRow("4. Laisser passer", "Attend ou s'ecarte quand le joueur bloque un passage etroit.", OfflineAI.PrefLaisserPasser),
		new FeatureRow("5. Petites envies des civils", "Courses rares des civils (boire, DAB, toilettes, provisions).", OfflineAI.PrefErrands),
		new FeatureRow("6. Alerte de gang sur temoignage", "Seuls les temoins alertent leurs allies proches, pas tout le gang.", OfflineAI.PrefTemoignage),
		new FeatureRow("7. Salutations selon le lien social", "Salutation adaptee au lien (amical, neutre, hostile).", OfflineAI.PrefSalutations),
		new FeatureRow("8. Bavardages entre voisins", "Deux civils inactifs echangent quelques mots, sans effet sur le jeu.", OfflineAI.PrefChatter),
		new FeatureRow("9. Repliques d'ambiance contextuelles", "Repliques contextuelles (metier, lieu, evenement), textes dans repliques.txt.", OfflineAI.PrefAmbiance)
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
		OriginalQualityLevel = QualitySettings.GetQualityLevel();
		// SOR_MOBILE_PROFILE=1 simulates a mobile platform on desktop: first launch applies and
		// saves the preset, later launches take the saved-prefs branch like a real mobile device.
		bool mobileProfile = Application.isMobilePlatform
			|| Application.platform == RuntimePlatform.Android
			|| Application.platform == RuntimePlatform.IPhonePlayer
			|| Environment.GetEnvironmentVariable("SOR_MOBILE_PROFILE") == "1";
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
		UnityEngine.Debug.Log("[OfflineOptions] defaults: quality=" + QualitySettings.names[OriginalQualityLevel] + " particles=100% camera=1.0 ai=100% fps=unlimited; current: quality=" + QualitySettings.names[Mathf.Clamp(QualityLevel, 0, QualitySettings.names.Length - 1)] + " particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "% camera=" + CameraDistance.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + " aiDiv=" + AiTickDivisor + " maxFps=" + MaxFps);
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
		Save();
		UnityEngine.Debug.Log("[OfflineOptions] mobile profile applied: quality=" + QualitySettings.names[QualityLevel]
			+ " particles=" + Mathf.RoundToInt(ParticleLimit * 100f) + "% camera=" + CameraDistance.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture)
			+ " aiDiv=" + AiTickDivisor + " vSync=" + QualitySettings.vSyncCount + " maxFps=" + MaxFps);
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
		if (Input.GetKeyDown(KeyCode.F1))
		{
			menuOpen = !menuOpen;
		}
		if (!menuOpen && ParticleLimit < 0.999f && Time.unscaledTime >= nextParticleScan)
		{
			nextParticleScan = Time.unscaledTime + 3f;
			ApplyParticleLimit();
		}
		if (optionsOverlay != null)
		{
			bool needOverlay = menuOpen;
			if (!needOverlay)
			{
				GameController g = GameController.gameController;
				needOverlay = g == null || !g.loadComplete;
			}
			if (optionsOverlay.enabled != needOverlay)
			{
				optionsOverlay.enabled = needOverlay;
			}
		}
	}

	private static Font GameFont()
	{
		GameController gc = GameController.gameController;
		if (gc != null)
		{
			if (gc.munroFont != null)
			{
				return gc.munroFont;
			}
			if (gc.joystixFont != null)
			{
				return gc.joystixFont;
			}
		}
		return GUI.skin != null ? GUI.skin.font : null;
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
			hintContent = new GUIContent("Options [F1]");
		}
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

	private void DrawFeatureRow(float x, float w, float cy, string title, string hint, string key)
	{
		bool classic = OfflineAI.ClassicMode;
		bool on = FeatureStoredOn(key);
		GUI.Label(new Rect(x + 24f, cy, w - 190f, 20f), title, titleStyle);
		GUI.Label(new Rect(x + 24f, cy + 18f, w - 190f, 16f), hint, smallStyle);
		if (DrawButton(new Rect(x + w - 140f, cy + 3f, 96f, 26f), on ? "Oui" : "Non", on))
		{
			SetFeature(key, !on);
		}
	}

	private void DrawClassicRow(float x, float w, float cy)
	{
		bool classic = OfflineAI.ClassicMode;
		GUI.Label(new Rect(x + 24f, cy, w - 190f, 20f), "11. IA classique (comportement d'origine)", titleStyle);
		GUI.Label(new Rect(x + 24f, cy + 18f, w - 190f, 16f), "Oui = tous les interrupteurs ci-dessus a Non ; Non = reglages individuels.", smallStyle);
		if (DrawButton(new Rect(x + w - 140f, cy + 3f, 96f, 26f), classic ? "Oui" : "Non", classic))
		{
			SetClassic(!classic);
		}
	}

	private void DrawDisplayPage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		string[] qnames = QualitySettings.names;
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "Qualite graphique : " + qnames[Mathf.Clamp(QualityLevel, 0, qnames.Length - 1)] + "   (defaut : " + qnames[Mathf.Clamp(OriginalQualityLevel, 0, qnames.Length - 1)] + ")", titleStyle);
		cy += 24f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetQuality(QualityLevel - 1);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetQuality(QualityLevel + 1);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), "Change QualitySettings (ombres, AA, textures, lumiere).", smallStyle);
		cy += 42f;

		int pi = IndexOfFloat(ParticleValues, ParticleLimit);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "Limite de particules : " + ParticleSteps[pi], titleStyle);
		cy += 24f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetParticles(ParticleValues[(pi + ParticleValues.Length - 1) % ParticleValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetParticles(ParticleValues[(pi + 1) % ParticleValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), "Plafonne ParticleSystem.maxParticles (100 % = defaut).", smallStyle);
		cy += 42f;

		int ci = IndexOfFloat(CameraValues, CameraDistance);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "Distance camera (zoom) : " + CameraSteps[ci], titleStyle);
		cy += 24f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetCamera(CameraValues[(ci + CameraValues.Length - 1) % CameraValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetCamera(CameraValues[(ci + 1) % CameraValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), "Multiplie orthographicSize (1.0x = defaut).", smallStyle);
		cy += 42f;

		int ai = IndexOfInt(AiValues, AiTickDivisor);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "Frequence ticks IA : " + AiSteps[ai], titleStyle);
		cy += 24f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetAi(AiValues[(ai + AiValues.Length - 1) % AiValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetAi(AiValues[(ai + 1) % AiValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), "IA des PNJ etalee sur 1, 2 ou 3 images (100 % = defaut).", smallStyle);
		cy += 42f;

		int fi = IndexOfInt(FpsValues, MaxFps);
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "FPS max : " + FpsSteps[fi], titleStyle);
		cy += 24f;
		if (DrawButton(new Rect(x + 24f, cy, 44f, 26f), "<"))
		{
			SetFps(FpsValues[(fi + FpsValues.Length - 1) % FpsValues.Length]);
		}
		if (DrawButton(new Rect(x + 76f, cy, 44f, 26f), ">"))
		{
			SetFps(FpsValues[(fi + 1) % FpsValues.Length]);
		}
		GUI.Label(new Rect(x + 132f, cy + 3f, w - 156f, 20f), "Application.targetFrameRate (Illimite = defaut).", smallStyle);
		cy += 46f;

		if (DrawButton(new Rect(x + 24f, cy, 160f, 30f), "Valeurs par defaut"))
		{
			ResetDefaults();
		}
		if (DrawButton(new Rect(x + 192f, cy, 210f, 30f), "Profil mobile 60 FPS"))
		{
			ApplyMobilePreset();
		}
		if (DrawButton(new Rect(x + w - 144f, cy, 120f, 30f), "Fermer [F1]"))
		{
			menuOpen = false;
		}
		GUI.Label(new Rect(x + 24f, cy + 34f, w - 48f, 18f), "Sauvegarde : prefs (pas .ssvsave) - Profil mobile : Fastest, particules 50 %, IA 1 image sur 3, 60 FPS.", smallStyle);
	}

	private void DrawAiPage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		for (int i = 0; i < FeatureRows.Length; i++)
		{
			DrawFeatureRow(x, w, cy, FeatureRows[i].Title, FeatureRows[i].Hint, FeatureRows[i].Key);
			cy += 40f;
		}
		DrawClassicRow(x, w, cy);

		float by = y + h - 60f;
		if (DrawButton(new Rect(x + 24f, by, 190f, 30f), "IA classique (tout a Non)"))
		{
			SetClassic(true);
		}
		GUI.Label(new Rect(x + 226f, by + 7f, 200f, 20f), "prefs sor.ai.* (pas .ssvsave)", smallStyle);
		if (DrawButton(new Rect(x + w - 144f, by, 120f, 30f), "Fermer [F1]"))
		{
			menuOpen = false;
		}
	}

	private void DrawAmbiancePage(float x, float y, float w, float h)
	{
		float cy = y + 64f;
		for (int i = AmbianceFeatureStart; i < FeatureRows.Length; i++)
		{
			DrawFeatureRow(x, w, cy, FeatureRows[i].Title, FeatureRows[i].Hint, FeatureRows[i].Key);
			cy += 40f;
		}
		cy += 4f;

		OfflineAI.EnsureTextsLoaded();
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), "Textes d'ambiance : " + OfflineAI.TextRelativePath, titleStyle);
		cy += 24f;
		string status;
		if (OfflineAI.TextsAvailable)
		{
			status = "Texte charge : " + OfflineAI.TextLineCount + " repliques, " + OfflineAI.TextCategoryCount + " categories.";
		}
		else
		{
			status = "Fichier absent ou vide : aucun texte (le jeu continue normalement).";
		}
		GUI.Label(new Rect(x + 24f, cy, w - 48f, 20f), status, smallStyle);
		cy += 20f;
		if (OfflineAI.TextCategoryCount > 0)
		{
			GUI.Label(new Rect(x + 24f, cy, w - 48f, 34f), "Categories : " + OfflineAI.TextCategorySummary, smallWrapStyle);
		}
		cy += 36f;
		if (DrawButton(new Rect(x + 24f, cy, 190f, 30f), "Recharger les textes"))
		{
			OfflineAI.ReloadTexts();
			UnityEngine.Debug.Log("[OfflineOptions] textes recharges");
		}
		GUI.Label(new Rect(x + 226f, cy + 7f, w - 250f, 20f), "Fichier externe, modifiable sans rebuild.", smallStyle);
		GUI.Label(new Rect(x + 24f, cy + 42f, w - 48f, 20f), "Les interrupteurs 7, 8 et 9 sont les memes que sur la page IA.", smallStyle);

		if (DrawButton(new Rect(x + w - 144f, y + h - 60f, 120f, 30f), "Fermer [F1]"))
		{
			menuOpen = false;
		}
	}

	public void DrawOverlayGUI()
	{
		EnsureStyles();
		if (!menuOpen)
		{
			GameController gcNow = GameController.gameController;
			if (gcNow != null && gcNow.loadComplete)
			{
				return;
			}
			if (Event.current != null && Event.current.type == EventType.Repaint)
			{
				GUI.Label(new Rect(8f, 8f, 140f, 22f), hintContent, hintStyle);
			}
			return;
		}
		float w = 640f;
		float h = 464f;
		float x = (Screen.width - w) * 0.5f;
		float y = (Screen.height - h) * 0.5f;
		GUI.Box(new Rect(x, y, w, h), GUIContent.none, boxStyle);
		GUI.Label(new Rect(x + 16f, y + 6f, w - 32f, 20f), "OPTIONS - Streets of Rogue", headerStyle);
		DrawTab(x + 24f, y + 30f, 150f, "Affichage", PageDisplay);
		DrawTab(x + 182f, y + 30f, 150f, "IA", PageAi);
		DrawTab(x + 340f, y + 30f, 150f, "Ambiance", PageAmbiance);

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
