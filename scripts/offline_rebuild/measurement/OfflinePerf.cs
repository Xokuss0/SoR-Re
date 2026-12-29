using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using UnityEngine;
using UnityEngine.Profiling;

/// <summary>
/// Optional measurement probe used only for OPTIM_LOG benchmarks.
/// It is inactive unless the environment variable SOR_BENCH_OUT is set.
/// No game logic depends on this class.
/// </summary>
public static class OfflinePerf
{
	public const int AgentFixedUpdate = 1;
	public const int FixedCombat = 2;
	public const int FixedPath = 3;
	public const int AgentOnCamera = 4;
	public const int StatusEffects = 5;
	public const int AgentUpdate = 6;
	public const int MeleeHitbox = 7;
	public const int Relationships = 8;
	public const int GunUpdate = 9;
	public const int PathfindingAI = 10;
	public const int UpdateCombat = 11;
	public const int GoalDetails = 12;
	public const int AgentHealthBar = 13;
	public const int UpdateAnim = 14;
	public const int ObjectUpdate = 15;
	public const int ItemOnCamera = 16;
	public const int UpdateItem = 17;
	public const int SoundHelper = 18;
	public const int Danger = 19;
	public const int Noise = 20;
	public const int Fire = 21;
	public const int Gas = 22;
	public const int WorldSpaceGUI = 23;
	public const int MainGUI = 24;
	public const int InteractionHelper = 25;
	public const int HealthBar = 26;
	public const int SkillBar = 27;
	public const int WeaponSelect = 28;
	public const int Stats = 29;
	public const int FpsCounter = 30;
	public const int Cinematics = 31;
	public const int Timer = 32;
	public const int AgentLateUpdate = 33;
	public const int MeleeLate = 34;
	public const int GunLate = 35;
	public const int LateCombat = 36;
	public const int AgentSpriteLate = 37;
	public const int HealthBarLate = 38;
	public const int StreamingWander = 39;
	public const int ObjectLate = 40;
	public const int ObjectRealOnCamera = 41;
	public const int ObjectSpriteLate = 42;
	public const int ItemLate = 43;
	public const int MovementLate = 44;
	public const int ItemSpriteLate = 45;
	public const int BulletLate = 46;
	public const int GasLate = 47;
	public const int AudioLate = 48;
	public const int MouseCursorLate = 49;
	public const int WorldSpaceGUILate = 50;
	public const int MainGUILate = 51;
	public const int BuffDisplayLate = 52;
	public const int EquippedSlotLate = 53;
	public const int MoneySlotLate = 54;
	public const int WeaponSelectLate = 55;
	public const int PoolCount = 56;

	public static readonly string[] Names = new string[]
	{
		"",
		"FixedUpdateAgents.AgentFixedUpdate",
		"FixedUpdateAgents.FixedUpdateCombat",
		"FixedUpdateAgents.FixedUpdatePathfindingAI",
		"UpdateAgents.AgentOnCamera",
		"UpdateAgents.StatusEffectsUpdate",
		"UpdateAgents.AgentUpdate",
		"UpdateAgents.MeleeHitboxUpdate",
		"UpdateAgents.UpdateRelationships",
		"UpdateAgents.GunUpdate",
		"UpdateAgents.UpdatePathfindingAI",
		"UpdateAgents.UpdateCombat",
		"UpdateAgents.UpdateGoalDetails",
		"UpdateAgents.UpdateAgentHealthBar",
		"UpdateAgents.UpdateAnim",
		"UpdateObjectReals.ObjectUpdate",
		"UpdateItems.ItemOnCamera",
		"UpdateItems.UpdateItem",
		"UpdateOther.UpdateSoundHelper",
		"UpdateOther.UpdateDanger",
		"UpdateOther.UpdateNoise",
		"UpdateOther.UpdateFire",
		"UpdateOther.UpdateGas",
		"UpdateInterface.WorldSpaceGUIUpdate",
		"UpdateInterface.MainGUIUpdate",
		"UpdateInterface.UpdateInteractionHelper",
		"UpdateInterface.UpdateHealthBar",
		"UpdateInterface.UpdateSkillBar",
		"UpdateInterface.UpdateWeaponSelectImage",
		"UpdateInterface.UpdateStats",
		"UpdateInterface.UpdateFPSCounter",
		"UpdateInterface.CinematicsUpdate",
		"UpdateInterface.UpdateTimer",
		"LateUpdateAgents.AgentLateUpdate",
		"LateUpdateAgents.MeleeLateUpdate",
		"LateUpdateAgents.GunLateUpdate",
		"LateUpdateAgents.LateUpdateCombat",
		"LateUpdateAgents.ObjectSpriteLateUpdate",
		"LateUpdateAgents.LateUpdateAgentHealthBar",
		"LateUpdateAgents.StreamingWanderUpdate",
		"LateUpdateObjectReals.ObjectLateUpdate",
		"LateUpdateObjectReals.ObjectRealOnCamera",
		"LateUpdateObjectReals.ObjectSpriteLateUpdate",
		"LateUpdateItems.ItemLateUpdate",
		"LateUpdateItems.LateUpdateMovement",
		"LateUpdateItems.ObjectSpriteLateUpdate",
		"LateUpdateOther.LateUpdateBullet",
		"LateUpdateOther.LateUpdateGas",
		"LateUpdateInterface.AudioHandlerLateUpdate",
		"LateUpdateInterface.LateUpdatMouseCursorSet",
		"LateUpdateInterface.WorldSpaceGUILateUpdate",
		"LateUpdateInterface.MainGUILateUpdate",
		"LateUpdateInterface.LateUpdateBuffDisplay",
		"LateUpdateInterface.LateUpdateEquippedItemSlot",
		"LateUpdateInterface.LateUpdateMoneySlot",
		"LateUpdateInterface.LateUpdateWeaponSelectImage"
	};

	private static readonly double[] totals = new double[PoolCount];
	private static readonly long[] calls = new long[PoolCount];
	private static readonly long[] allocTotals = new long[PoolCount];
	private static readonly long[] allocEvents = new long[PoolCount];
	private static GcGetTotalBytesFn gcTotalBytesFn;
	public static string CounterName = "unavailable";

	public const int DiagCount = 48;
	public static readonly string[] DiagNames = new string[]
	{
		"Clock.Update",
		"ObjectInfo.LateUpdate",
		"NuggetSlot.Update",
		"Minimap.Update",
		"StreamingWorld.Update",
		"WeaponSlot.Update",
		"EquippedItemSlot.LateUpdateEquippedItemSlot",
		"StatusText.LateUpdate",
		"ItemHitbox.DestroyMe",
		"OfflineRuntime.Update",
		"OfflineOptions.Update",
		"Updater.Update",
		"Updater.UpdateAgents",
		"Updater.UpdateObjectReals",
		"Updater.UpdateItems",
		"Updater.UpdateOther",
		"Updater.UpdateInterface",
		"Quests.Update",
		"Quests.QuestUpdate",
		"Quests.BigQuestUpdate",
		"RewiredStandaloneInputModule.UpdateModule",
		"RewiredStandaloneInputModule.Process",
		"GameController.Update",
		"TwitchChatClient.Update",
		"StatusEffectDisplay.Update",
		"InvInterface.Update",
		"PlayerControl.Update",
		"StatsScreen.Update",
		"CharacterSheet.Update",
		"CameraScript.Update",
		"LoadLevel.Update",
		"QuestMarkerSmall.Update",
		"TargetBox.Update",
		"ArcadeGUI.Update",
		"ObjectColliderChild.Update",
		"ParticleEffect.Update",
		"PlayerIndicator.Update",
		"SelectableHelper.Update",
		"PauseFreeCamera.Update",
		"CharacterCreation.Update",
		"CharacterSelect.Update",
		"DialogueBox.Update",
		"ScrollingMenu.Update",
		"QuestSlotBig.Update",
		"CreditsList.Update",
		"ControlMapper.Update",
		"Updater.FixedUpdateAgents",
		""
	};
	private static readonly long[] diagAllocBytes = new long[DiagCount];
	private static readonly long[] diagAllocCalls = new long[DiagCount];
	private static long allocStart;
	private static long phaseFixedStart;
	private static long phaseUpdateStart;
	private static long phaseLateStart;
	private static bool phaseFixedActive;
	private static bool phaseUpdateActive;
	private static bool phaseLateActive;
	private static long phaseFixedBytes;
	private static long phaseUpdateBytes;
	private static long phaseLateBytes;
	public const int PhaseSegmentCount = 4;
	private static readonly int[,] phaseBucketFrames = new int[PhaseSegmentCount, 10];
	private static readonly long[,] phaseBucketBytes = new long[PhaseSegmentCount, 10];
	private static long phaseUpdateEndGc;
	private static bool phaseUpdateEndValid;
	private static long phaseLateEndGc;
	private static bool phaseLateEndValid;

	private static void RecordPhaseBucket(int segment, long bytes)
	{
		int b;
		if (bytes <= 0) b = 0;
		else if (bytes <= 16) b = 1;
		else if (bytes <= 32) b = 2;
		else if (bytes <= 64) b = 3;
		else if (bytes <= 128) b = 4;
		else if (bytes <= 256) b = 5;
		else if (bytes <= 512) b = 6;
		else if (bytes <= 1024) b = 7;
		else if (bytes <= 4096) b = 8;
		else b = 9;
		phaseBucketFrames[segment, b]++;
		phaseBucketBytes[segment, b] += bytes;
	}

	public static int[] GetPhaseBucketFrames(int segment)
	{
		int[] copy = new int[10];
		for (int i = 0; i < 10; i++) copy[i] = phaseBucketFrames[segment, i];
		return copy;
	}

	public static long[] GetPhaseBucketBytes(int segment)
	{
		long[] copy = new long[10];
		for (int i = 0; i < 10; i++) copy[i] = phaseBucketBytes[segment, i];
		return copy;
	}

	[UnmanagedFunctionPointer(CallingConvention.Cdecl)]
	public delegate ulong GcGetTotalBytesFn();

	[DllImport("libdl.so.2")]
	private static extern IntPtr dlopen(string filename, int flag);

	[DllImport("libdl.so.2")]
	private static extern IntPtr dlsym(IntPtr handle, string symbol);

	public static void BindGcCounter()
	{
		try
		{
			string path = Path.Combine(Application.dataPath, "MonoBleedingEdge/x86_64/libmonobdwgc-2.0.so");
			IntPtr handle = IntPtr.Zero;
			if (File.Exists(path))
			{
				handle = dlopen(path, 1);
			}
			if (handle == IntPtr.Zero)
			{
				handle = dlopen("libmonobdwgc-2.0.so", 1);
			}
			if (handle == IntPtr.Zero)
			{
				handle = dlopen("libmonobdwgc-2.0.so", 5);
			}
			if (handle == IntPtr.Zero)
			{
				return;
			}
			IntPtr sym = dlsym(handle, "GC_get_total_bytes");
			if (sym == IntPtr.Zero)
			{
				return;
			}
			gcTotalBytesFn = (GcGetTotalBytesFn)Marshal.GetDelegateForFunctionPointer(sym, typeof(GcGetTotalBytesFn));
			CounterName = "GC_get_total_bytes";
		}
		catch
		{
		}
	}

	public static ulong ReadGcTotalBytes()
	{
		return gcTotalBytesFn != null ? gcTotalBytesFn() : 0UL;
	}

	public static readonly bool Active = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("SOR_BENCH_OUT"));
	public static readonly bool MeasureAlloc = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("SOR_BENCH_ALLOC"));
	public static bool Measuring;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
	private static void Boot()
	{
		if (!Active)
		{
			return;
		}
		BindGcCounter();
		try
		{
			GameObject go = new GameObject("OfflinePerfProbe");
			UnityEngine.Object.DontDestroyOnLoad(go);
			go.AddComponent<OfflinePerfProbe>();
			if (MeasureAlloc)
			{
				GameObject phaseGo = new GameObject("OfflinePerfPhaseMarkers");
				UnityEngine.Object.DontDestroyOnLoad(phaseGo);
				phaseGo.AddComponent<OfflinePerfPhaseEarly>();
				phaseGo.AddComponent<OfflinePerfPhaseLate>();
			}
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[PerfProbe] boot failed: " + e.Message);
		}
	}

	public static long Begin()
	{
		if (!Measuring)
		{
			return 0L;
		}
		if (MeasureAlloc)
		{
			allocStart = (long)ReadGcTotalBytes();
		}
		return Stopwatch.GetTimestamp();
	}

	public static void End(int id, long start)
	{
		if (start == 0L)
		{
			return;
		}
		if (MeasureAlloc && Measuring)
		{
			long d = (long)ReadGcTotalBytes() - allocStart;
			if (d > 0)
			{
				allocTotals[id] += d;
				allocEvents[id]++;
			}
		}
		if (!Measuring)
		{
			return;
		}
		double ms = (Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency;
		totals[id] += ms;
		calls[id]++;
	}

	public static void Reset()
	{
		for (int i = 0; i < PoolCount; i++)
		{
			totals[i] = 0.0;
			calls[i] = 0;
			allocTotals[i] = 0L;
			allocEvents[i] = 0L;
		}
		for (int i = 0; i < DiagCount; i++)
		{
			diagAllocBytes[i] = 0L;
			diagAllocCalls[i] = 0L;
		}
		phaseFixedActive = false;
		phaseUpdateActive = false;
		phaseLateActive = false;
		phaseFixedBytes = 0L;
		phaseUpdateBytes = 0L;
		phaseLateBytes = 0L;
		phaseUpdateEndValid = false;
		phaseLateEndValid = false;
		for (int s = 0; s < PhaseSegmentCount; s++)
		{
			for (int b = 0; b < 10; b++)
			{
				phaseBucketFrames[s, b] = 0;
				phaseBucketBytes[s, b] = 0L;
			}
		}
	}

	public static double[] GetTotalsCopy()
	{
		double[] copy = new double[PoolCount];
		Array.Copy(totals, copy, PoolCount);
		return copy;
	}

	public static long[] GetCallsCopy()
	{
		long[] copy = new long[PoolCount];
		Array.Copy(calls, copy, PoolCount);
		return copy;
	}

	public static long[] GetAllocTotalsCopy()
	{
		long[] copy = new long[PoolCount];
		Array.Copy(allocTotals, copy, PoolCount);
		return copy;
	}

	public static long[] GetAllocEventsCopy()
	{
		long[] copy = new long[PoolCount];
		Array.Copy(allocEvents, copy, PoolCount);
		return copy;
	}

	public static long[] GetDiagAllocBytesCopy()
	{
		long[] copy = new long[DiagCount];
		Array.Copy(diagAllocBytes, copy, DiagCount);
		return copy;
	}

	public static long[] GetDiagAllocCallsCopy()
	{
		long[] copy = new long[DiagCount];
		Array.Copy(diagAllocCalls, copy, DiagCount);
		return copy;
	}

	public static long DiagBegin()
	{
		if (!Measuring || !MeasureAlloc)
		{
			return 0L;
		}
		return (long)ReadGcTotalBytes();
	}

	public static void DiagEnd(int id, long gcStart)
	{
		if (gcStart == 0L || !Measuring || !MeasureAlloc || id < 0 || id >= DiagCount)
		{
			return;
		}
		long d = (long)ReadGcTotalBytes() - gcStart;
		if (d > 0)
		{
			diagAllocBytes[id] += d;
		}
		diagAllocCalls[id]++;
	}

	public static void DiagUpdateStart()
	{
		if (!Measuring || !MeasureAlloc)
		{
			phaseUpdateActive = false;
			return;
		}
		long now = (long)ReadGcTotalBytes();
		if (phaseLateEndValid)
		{
			RecordPhaseBucket(3, now - phaseLateEndGc);
			phaseLateEndValid = false;
		}
		phaseUpdateStart = now;
		phaseUpdateActive = true;
	}

	public static void DiagUpdateEnd()
	{
		if (!phaseUpdateActive || !Measuring || !MeasureAlloc)
		{
			phaseUpdateActive = false;
			return;
		}
		long now = (long)ReadGcTotalBytes();
		if (now > phaseUpdateStart)
		{
			phaseUpdateBytes += now - phaseUpdateStart;
		}
		RecordPhaseBucket(0, now - phaseUpdateStart);
		phaseUpdateEndGc = now;
		phaseUpdateEndValid = true;
		phaseUpdateActive = false;
	}

	public static void DiagLateStart()
	{
		if (!Measuring || !MeasureAlloc)
		{
			phaseLateActive = false;
			return;
		}
		long now = (long)ReadGcTotalBytes();
		if (phaseUpdateEndValid)
		{
			RecordPhaseBucket(1, now - phaseUpdateEndGc);
			phaseUpdateEndValid = false;
		}
		phaseLateStart = now;
		phaseLateActive = true;
	}

	public static void DiagLateEnd()
	{
		if (!phaseLateActive || !Measuring || !MeasureAlloc)
		{
			phaseLateActive = false;
			return;
		}
		long now = (long)ReadGcTotalBytes();
		if (now > phaseLateStart)
		{
			phaseLateBytes += now - phaseLateStart;
		}
		RecordPhaseBucket(2, now - phaseLateStart);
		phaseLateEndGc = now;
		phaseLateEndValid = true;
		phaseLateActive = false;
	}

	public static void DiagFixedStart()
	{
		if (!Measuring || !MeasureAlloc)
		{
			phaseFixedActive = false;
			return;
		}
		phaseFixedStart = (long)ReadGcTotalBytes();
		phaseFixedActive = true;
	}

	public static void DiagFixedEnd()
	{
		if (!phaseFixedActive || !Measuring || !MeasureAlloc)
		{
			phaseFixedActive = false;
			return;
		}
		long now = (long)ReadGcTotalBytes();
		if (now > phaseFixedStart)
		{
			phaseFixedBytes += now - phaseFixedStart;
		}
		phaseFixedActive = false;
	}

	public static long GetPhaseFixedBytes()
	{
		return phaseFixedBytes;
	}

	public static long GetPhaseUpdateBytes()
	{
		return phaseUpdateBytes;
	}

	public static long GetPhaseLateBytes()
	{
		return phaseLateBytes;
	}
}

public class OfflinePerfProbe : MonoBehaviour
{
	private const int MaxFrames = 240000;
	private string outPath;
	private double durationSeconds = 60.0;
	private double settleSeconds = 3.0;
	private double[] frames;
	private double[] gcFrames;
	private long[] allocFrames;
	private bool[] gcFlags;
	private int frameCount;
	private bool prevTitle;
	private bool prevReady;
	private bool loadRecorded;
	private bool sceneStable = true;
	private int startCurLevel = -1;
	private bool prevTransition;
	private double titleExitAt = -1.0;
	private double transitionStartAt = -1.0;
	private double readyAt = -1.0;
	private double windowStartAt = -1.0;
	private double windowStartTs;
	private long lastAlloc;
	private long lastWriteTs;
	private int lastGc0;
	private int lastGc1;
	private int lastGc2;
	private int startGc0;
	private int startGc1;
	private int startGc2;
	private long startAlloc;
	private bool windowStarted;
	private bool finalizing;
	private bool written;
	private double altSeconds;
	private int[] altSequence;
	private int altBlockIndex;
	private int altBlockStartFrame;
	private double altBlockStartAt = -1.0;
	private readonly List<string> altBlocks = new List<string>();
	private ulong gcTotalStart;
	private ulong gcTotalEnd;
	private string gcCounterName = "unavailable";
	private double loadTitleToReadyMs = -1.0;
	private double loadTransitionToReadyMs = -1.0;
	private double loadReadyRealtime = -1.0;
	private string rssStartKb = "";
	private string monoStart = "";
	private float playerHealthStart;
	private float playerHealthMaxStart;
	private float playerXStart;
	private float playerYStart;
	private int agentsCountStart;
	private int objectsUpdateCountStart;
	private int itemsCountStart;
	private int curLevelStart;
	private int skillLevelStart;
	private int skillPointsStart;
	private string activeOnGuiSummary = "";
	private string activeBehaviourSummary = "";
	private string overlaySummary = "";
	private string clockSummary = "";

	private static string Env(string name, string fallback)
	{
		string v = Environment.GetEnvironmentVariable(name);
		return string.IsNullOrEmpty(v) ? fallback : v;
	}


	private void Awake()
	{
		outPath = Env("SOR_BENCH_OUT", "/tmp/sor-bench.json");
		double parsed;
		if (double.TryParse(Env("SOR_BENCH_SECONDS", "60"), NumberStyles.Float, CultureInfo.InvariantCulture, out parsed) && parsed > 1.0)
		{
			durationSeconds = parsed;
		}
		if (double.TryParse(Env("SOR_BENCH_SETTLE", "3"), NumberStyles.Float, CultureInfo.InvariantCulture, out parsed) && parsed >= 0.0)
		{
			settleSeconds = parsed;
		}
		frames = new double[MaxFrames];
		gcFrames = new double[MaxFrames];
		allocFrames = new long[MaxFrames];
		gcFlags = new bool[MaxFrames];
		gcCounterName = OfflinePerf.CounterName;
		UnityEngine.Debug.Log("[PerfProbe] gc counter=" + gcCounterName);
		double altParsed;
		if (double.TryParse(Env("SOR_BENCH_ALT_SECONDS", ""), NumberStyles.Float, CultureInfo.InvariantCulture, out altParsed) && altParsed >= 1.0)
		{
			altSeconds = altParsed;
			string seq = Env("SOR_BENCH_ALT_SEQUENCE", "0,15,15,0");
			string[] parts = seq.Split(',');
			List<int> parsedSeq = new List<int>();
			for (int i = 0; i < parts.Length; i++)
			{
				int m;
				if (int.TryParse(parts[i].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out m))
				{
					parsedSeq.Add(m);
				}
			}
			altSequence = parsedSeq.Count > 0 ? parsedSeq.ToArray() : new int[] { 0, 15, 15, 0 };
			UnityEngine.Debug.Log("[PerfProbe] alt seconds=" + altSeconds.ToString(CultureInfo.InvariantCulture) + " sequence=" + seq);
		}
	}

	private static double Now()
	{
		return Time.realtimeSinceStartup;
	}

	private static string GetProcField(string key)
	{
		try
		{
			string[] lines = File.ReadAllLines("/proc/self/status");
			for (int i = 0; i < lines.Length; i++)
			{
				if (lines[i].StartsWith(key, StringComparison.Ordinal))
				{
					return lines[i].Substring(key.Length).Trim();
				}
			}
		}
		catch
		{
		}
		return "";
	}

	private static long GetProcKb(string s)
	{
		if (string.IsNullOrEmpty(s))
		{
			return -1L;
		}
		string[] parts = s.Split(new char[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
		long value;
		if (parts.Length > 0 && long.TryParse(parts[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out value))
		{
			return value;
		}
		return -1L;
	}

	private void CaptureStartGameState(GameController gc)
	{
		try
		{
			Agent p = gc.playerAgent;
			playerHealthStart = p != null ? p.health : -1f;
			playerHealthMaxStart = p != null ? p.healthMax : -1f;
			playerXStart = p != null ? p.curPosLateUpdate.x : 0f;
			playerYStart = p != null ? p.curPosLateUpdate.y : 0f;
			curLevelStart = gc.sessionDataBig != null ? gc.sessionDataBig.curLevel : -1;
			agentsCountStart = gc.agentList != null ? gc.agentList.Count : -1;
			objectsUpdateCountStart = gc.objectRealListUpdate != null ? gc.objectRealListUpdate.Count : -1;
			itemsCountStart = gc.itemList != null ? gc.itemList.Count : -1;
			int slot = p != null ? p.isPlayer : 1;
			if (gc.sessionData != null && gc.sessionData.skillLevel != null && slot >= 0 && slot < gc.sessionData.skillLevel.Length)
			{
				skillLevelStart = gc.sessionData.skillLevel[slot];
				skillPointsStart = gc.sessionData.skillPoints[slot];
			}
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[PerfProbe] start state error: " + e.Message);
		}
	}

	private static bool HasOnGuiMethod(Type t)
	{
		while (t != null && t != typeof(MonoBehaviour) && t != typeof(object))
		{
			if (t.GetMethod("OnGUI", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly) != null)
			{
				return true;
			}
			t = t.BaseType;
		}
		return false;
	}

	private static string JoinCounts(Dictionary<string, int> map)
	{
		List<string> keys = new List<string>(map.Keys);
		keys.Sort(StringComparer.Ordinal);
		StringBuilder sb = new StringBuilder();
		for (int i = 0; i < keys.Count; i++)
		{
			if (i > 0)
			{
				sb.Append(", ");
			}
			sb.Append(keys[i]).Append(":").Append(map[keys[i]]);
		}
		return sb.ToString();
	}

	private void CaptureActiveDiagnostics()
	{
		try
		{
			Dictionary<string, int> all = new Dictionary<string, int>();
			Dictionary<string, int> ongui = new Dictionary<string, int>();
			StringBuilder overlays = new StringBuilder();
			MonoBehaviour[] comps = Resources.FindObjectsOfTypeAll<MonoBehaviour>();
			for (int i = 0; i < comps.Length; i++)
			{
				MonoBehaviour mb = comps[i];
				if (mb == null || !mb.gameObject.scene.IsValid() || !mb.enabled || !mb.gameObject.activeInHierarchy)
				{
					continue;
				}
				Type t = mb.GetType();
				string n = t.Name;
				int c;
				if (all.TryGetValue(n, out c))
				{
					all[n] = c + 1;
				}
				else
				{
					all[n] = 1;
				}
				if (HasOnGuiMethod(t))
				{
					if (ongui.TryGetValue(n, out c))
					{
						ongui[n] = c + 1;
					}
					else
					{
						ongui[n] = 1;
					}
				}
				if (t == typeof(OfflineOverlay))
				{
					if (overlays.Length > 0)
					{
						overlays.Append(",");
					}
					overlays.Append(mb.gameObject.name);
				}
			}
			activeBehaviourSummary = JoinCounts(all);
			activeOnGuiSummary = JoinCounts(ongui);
			overlaySummary = overlays.ToString();
			int clockCount = 0;
			bool anyActive = false;
			bool anyEnabled = false;
			bool anyCounting = false;
			Clock[] clocks = Resources.FindObjectsOfTypeAll<Clock>();
			for (int i = 0; i < clocks.Length; i++)
			{
				Clock clk = clocks[i];
				if (clk == null || !clk.gameObject.scene.IsValid())
				{
					continue;
				}
				clockCount++;
				if (clk.gameObject.activeInHierarchy)
				{
					anyActive = true;
				}
				if (clk.enabled)
				{
					anyEnabled = true;
				}
				if (clk.countingDown)
				{
					anyCounting = true;
				}
			}
			clockSummary = "count=" + clockCount + " activeInHierarchy=" + (anyActive ? "1" : "0") + " enabled=" + (anyEnabled ? "1" : "0") + " countingDown=" + (anyCounting ? "1" : "0");
		}
		catch (Exception e)
		{
			activeBehaviourSummary = "capture error: " + e.Message;
		}
	}

	private void AppendAllocDiag(StringBuilder sb, int n, double allocSum)
	{
		bool enabled = OfflinePerf.MeasureAlloc;
		sb.Append("  \"allocDiag\": {\n");
		sb.Append("    \"enabled\": ").Append(enabled ? "true" : "false").Append(",\n");
		long leafTotal = 0L;
		long[] leafBytes = OfflinePerf.GetAllocTotalsCopy();
		long[] leafEvents = OfflinePerf.GetAllocEventsCopy();
		long[] leafCalls = OfflinePerf.GetCallsCopy();
		List<int> leafOrder = new List<int>();
		for (int i = 1; i < OfflinePerf.PoolCount; i++)
		{
			leafTotal += leafBytes[i];
			if (leafBytes[i] > 0)
			{
				leafOrder.Add(i);
			}
		}
		leafOrder.Sort(delegate(int a, int b) { return leafBytes[b].CompareTo(leafBytes[a]); });
		sb.Append("    \"leafAllocTotalBytes\": ").Append(leafTotal).Append(",\n");
		sb.Append("    \"leafAllocTop\": [\n");
		int leafLimit = Math.Min(leafOrder.Count, 20);
		for (int k = 0; k < leafLimit; k++)
		{
			int id = leafOrder[k];
			sb.Append("      {\"name\": \"").Append(JsonEscape(OfflinePerf.Names[id])).Append("\", \"bytes\": ").Append(leafBytes[id]).Append(", \"events\": ").Append(leafEvents[id]).Append(", \"calls\": ").Append(leafCalls[id]).Append("}");
			sb.Append(k + 1 < leafLimit ? ",\n" : "\n");
		}
		sb.Append("    ],\n");
		long[] extBytes = OfflinePerf.GetDiagAllocBytesCopy();
		long[] extCalls = OfflinePerf.GetDiagAllocCallsCopy();
		sb.Append("    \"external\": [\n");
		int extCount = 0;
		for (int i = 0; i < OfflinePerf.DiagCount; i++)
		{
			if (extCalls[i] > 0 && !string.IsNullOrEmpty(OfflinePerf.DiagNames[i]))
			{
				extCount++;
			}
		}
		int extWritten = 0;
		for (int i = 0; i < OfflinePerf.DiagCount; i++)
		{
			if (extCalls[i] > 0 && !string.IsNullOrEmpty(OfflinePerf.DiagNames[i]))
			{
				extWritten++;
				sb.Append("      {\"name\": \"").Append(JsonEscape(OfflinePerf.DiagNames[i])).Append("\", \"bytes\": ").Append(extBytes[i]).Append(", \"calls\": ").Append(extCalls[i]).Append("}");
				sb.Append(extWritten < extCount ? ",\n" : "\n");
			}
		}
		sb.Append("    ],\n");
		long phaseFixed = OfflinePerf.GetPhaseFixedBytes();
		long phaseUpdate = OfflinePerf.GetPhaseUpdateBytes();
		long phaseLate = OfflinePerf.GetPhaseLateBytes();
		long frameTotal = (long)allocSum;
		long accounted = phaseFixed + phaseUpdate + phaseLate;
		sb.Append("    \"phases\": {\"fixedUpdateBytes\": ").Append(phaseFixed).Append(", \"updateBytes\": ").Append(phaseUpdate).Append(", \"lateUpdateBytes\": ").Append(phaseLate).Append(", \"accountedBytes\": ").Append(accounted).Append(", \"frameTotalBytes\": ").Append(frameTotal).Append(", \"unaccountedBytes\": ").Append(frameTotal - accounted).Append("},\n");
		string[] buckets = new string[] { "0", "1-16", "17-32", "33-64", "65-128", "129-256", "257-512", "513-1024", "1025-4096", ">4096" };
		int[] bucketFrames = new int[buckets.Length];
		long[] bucketBytes = new long[buckets.Length];
		int zeroFrames = 0;
		List<int> spikes = new List<int>();
		for (int i = 0; i < n; i++)
		{
			long d = allocFrames[i];
			int b;
			if (d <= 0) { b = 0; zeroFrames++; }
			else
			{
				spikes.Add(i);
				if (d <= 16) b = 1;
				else if (d <= 32) b = 2;
				else if (d <= 64) b = 3;
				else if (d <= 128) b = 4;
				else if (d <= 256) b = 5;
				else if (d <= 512) b = 6;
				else if (d <= 1024) b = 7;
				else if (d <= 4096) b = 8;
				else b = 9;
			}
			bucketFrames[b]++;
			bucketBytes[b] += d;
		}
		sb.Append("    \"zeroAllocFrames\": ").Append(zeroFrames).Append(",\n");
		sb.Append("    \"histogram\": [\n");
		for (int i = 0; i < buckets.Length; i++)
		{
			sb.Append("      {\"bucket\": \"").Append(buckets[i]).Append("\", \"frames\": ").Append(bucketFrames[i]).Append(", \"bytes\": ").Append(bucketBytes[i]).Append("}");
			sb.Append(i + 1 < buckets.Length ? ",\n" : "\n");
		}
		sb.Append("    ],\n");
		sb.Append("    \"phaseBuckets\": {\n");
		string[] phaseNames = new string[] { "update", "afterUpdate", "late", "postLate" };
		for (int s = 0; s < OfflinePerf.PhaseSegmentCount; s++)
		{
			int[] pf = OfflinePerf.GetPhaseBucketFrames(s);
			long[] pb = OfflinePerf.GetPhaseBucketBytes(s);
			sb.Append("      \"").Append(phaseNames[s]).Append("\": [");
			for (int i = 0; i < buckets.Length; i++)
			{
				sb.Append("{\"bucket\":\"").Append(buckets[i]).Append("\",\"frames\":").Append(pf[i]).Append(",\"bytes\":").Append(pb[i]).Append("}");
				if (i + 1 < buckets.Length) sb.Append(",");
			}
			sb.Append("]");
			sb.Append(s + 1 < OfflinePerf.PhaseSegmentCount ? ",\n" : "\n");
		}
		sb.Append("    },\n");
		spikes.Sort(delegate(int a, int b) { return allocFrames[b].CompareTo(allocFrames[a]); });
		int spikeLimit = Math.Min(spikes.Count, 20);
		sb.Append("    \"topAllocFrames\": [\n");
		for (int k = 0; k < spikeLimit; k++)
		{
			int idx = spikes[k];
			double atMs = 0.0;
			for (int j = 0; j <= idx && j < n; j++)
			{
				atMs += frames[j];
			}
			sb.Append("      {\"frame\": ").Append(idx).Append(", \"atSec\": ").Append(F(atMs / 1000.0)).Append(", \"frameMs\": ").Append(F(frames[idx])).Append(", \"bytes\": ").Append(allocFrames[idx]).Append("}");
			sb.Append(k + 1 < spikeLimit ? ",\n" : "\n");
		}
		sb.Append("    ],\n");
		sb.Append("    \"activeOnGui\": \"").Append(JsonEscape(activeOnGuiSummary)).Append("\",\n");
		sb.Append("    \"activeBehaviours\": \"").Append(JsonEscape(activeBehaviourSummary)).Append("\",\n");
		sb.Append("    \"overlays\": \"").Append(JsonEscape(overlaySummary)).Append("\",\n");
		sb.Append("    \"clock\": \"").Append(JsonEscape(clockSummary)).Append("\"\n");
		sb.Append("  }\n");
	}

	private static string JsonEscape(string s)
	{
		if (s == null)
		{
			return "";
		}
		return s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ").Replace("\r", " ");
	}

	private static string F(double v)
	{
		return v.ToString("0.###", CultureInfo.InvariantCulture);
	}

	private void WriteResult(GameController gc)
	{
		double elapsed = Now() - windowStartAt;
		int n = frameCount;
		double[] sorted = new double[n];
		Array.Copy(frames, sorted, n);
		Array.Sort(sorted);
		double sum = 0.0;
		double allocSum = 0.0;
		int allocFramesCount = 0;
		long allocMax = 0;
		int gcFramesCount = 0;
		double gcMsSum = 0.0;
		double gcMsMax = 0.0;
		for (int i = 0; i < n; i++)
		{
			sum += frames[i];
			allocSum += allocFrames[i];
			if (allocFrames[i] > 0)
			{
				allocFramesCount++;
			}
			if (allocFrames[i] > allocMax)
			{
				allocMax = allocFrames[i];
			}
			if (gcFlags[i])
			{
				gcFramesCount++;
				gcMsSum += frames[i];
				if (frames[i] > gcMsMax)
				{
					gcMsMax = frames[i];
				}
			}
		}
		double avg = n > 0 ? sum / n : 0.0;
		double p50 = n > 0 ? sorted[n / 2] : 0.0;
		double p95 = n > 0 ? sorted[Math.Min(n - 1, (int)(n * 0.95))] : 0.0;
		double p99 = n > 0 ? sorted[Math.Min(n - 1, (int)(n * 0.99))] : 0.0;
		double worst = n > 0 ? sorted[n - 1] : 0.0;
		int slowCount = Math.Max(1, (int)Math.Ceiling(n * 0.01));
		double slowSum = 0.0;
		for (int i = n - slowCount; i < n; i++)
		{
			slowSum += sorted[i];
		}
		double slowAvg = slowCount > 0 ? slowSum / slowCount : 0.0;
		double fpsAvg = elapsed > 0.0 ? n / elapsed : 0.0;
		double fps1Low = slowAvg > 0.0 ? 1000.0 / slowAvg : 0.0;
		int endGc0 = GC.CollectionCount(0);
		int endGc1 = GC.CollectionCount(1);
		int endGc2 = GC.CollectionCount(2);
		string rssEnd = GetProcField("VmRSS:");
		string rssPeak = GetProcField("VmHWM:");
		string monoEnd = "";
		string monoReserved = "";
		string monoUsed = "";
		try
		{
			monoEnd = Profiler.GetMonoUsedSizeLong().ToString(CultureInfo.InvariantCulture);
			monoReserved = Profiler.GetTotalReservedMemoryLong().ToString(CultureInfo.InvariantCulture);
			monoUsed = Profiler.GetTotalAllocatedMemoryLong().ToString(CultureInfo.InvariantCulture);
		}
		catch
		{
		}
		double endHealth = -1.0;
		double endHealthMax = -1.0;
		double endX = 0.0;
		double endY = 0.0;
		int agentsEnd = -1;
		int objectsUpdateEnd = -1;
		int itemsEnd = -1;
		int curLevelEnd = -1;
		int skillLevelEnd = -1;
		int skillPointsEnd = -1;
		try
		{
			Agent p = gc.playerAgent;
			if (p != null)
			{
				endHealth = p.health;
				endHealthMax = p.healthMax;
				endX = p.curPosLateUpdate.x;
				endY = p.curPosLateUpdate.y;
			}
			curLevelEnd = gc.sessionDataBig != null ? gc.sessionDataBig.curLevel : -1;
			agentsEnd = gc.agentList != null ? gc.agentList.Count : -1;
			objectsUpdateEnd = gc.objectRealListUpdate != null ? gc.objectRealListUpdate.Count : -1;
			itemsEnd = gc.itemList != null ? gc.itemList.Count : -1;
			int slot = p != null ? p.isPlayer : 1;
			if (gc.sessionData != null && gc.sessionData.skillLevel != null && slot >= 0 && slot < gc.sessionData.skillLevel.Length)
			{
				skillLevelEnd = gc.sessionData.skillLevel[slot];
				skillPointsEnd = gc.sessionData.skillPoints[slot];
			}
		}
		catch
		{
		}
		double[] totals = OfflinePerf.GetTotalsCopy();
		long[] calls = OfflinePerf.GetCallsCopy();
		List<int> order = new List<int>();
		for (int i = 1; i < OfflinePerf.PoolCount; i++)
		{
			if (calls[i] > 0)
			{
				order.Add(i);
			}
		}
		order.Sort(delegate(int a, int b) { return totals[b].CompareTo(totals[a]); });
		StringBuilder sb = new StringBuilder(8192);
		sb.Append("{\n");
		sb.Append("  \"version\": 1,\n");
		sb.Append("  \"label\": \"").Append(JsonEscape(Env("SOR_BENCH_LABEL", ""))).Append("\",\n");
		sb.Append("  \"build\": \"").Append(JsonEscape(Env("SOR_BENCH_BUILD", "baseline"))).Append("\",\n");
		sb.Append("  \"scene\": \"resume_save_level_7_scripted_60s\",\n");
		sb.Append("  \"durationSeconds\": ").Append(F(elapsed)).Append(",\n");
		sb.Append("  \"frames\": ").Append(n).Append(",\n");
		sb.Append("  \"fpsAvg\": ").Append(F(fpsAvg)).Append(",\n");
		sb.Append("  \"fps1Low\": ").Append(F(fps1Low)).Append(",\n");
		sb.Append("  \"frameMsAvg\": ").Append(F(avg)).Append(",\n");
		sb.Append("  \"frameMsP50\": ").Append(F(p50)).Append(",\n");
		sb.Append("  \"frameMsP95\": ").Append(F(p95)).Append(",\n");
		sb.Append("  \"frameMsP99\": ").Append(F(p99)).Append(",\n");
		sb.Append("  \"frameMsWorst\": ").Append(F(worst)).Append(",\n");
		sb.Append("  \"gcAllocTotalBytes\": ").Append(allocSum.ToString("0", CultureInfo.InvariantCulture)).Append(",\n");
		sb.Append("  \"gcAllocCounter\": \"").Append(JsonEscape(gcCounterName)).Append("\",\n");
		sb.Append("  \"gcCounterStartBytes\": ").Append(gcTotalStart.ToString(CultureInfo.InvariantCulture)).Append(",\n");
		sb.Append("  \"gcCounterEndBytes\": ").Append(gcTotalEnd.ToString(CultureInfo.InvariantCulture)).Append(",\n");
		sb.Append("  \"sceneStable\": ").Append(sceneStable ? "true" : "false").Append(",\n");
		sb.Append("  \"gcAllocBytesPerFrame\": ").Append(F(n > 0 ? allocSum / n : 0.0)).Append(",\n");
		sb.Append("  \"gcAllocFrames\": ").Append(allocFramesCount).Append(",\n");
		sb.Append("  \"gcAllocMaxBytesInFrame\": ").Append(allocMax).Append(",\n");
		sb.Append("  \"gcCollections\": {\"gen0\": ").Append(endGc0 - startGc0).Append(", \"gen1\": ").Append(endGc1 - startGc1).Append(", \"gen2\": ").Append(endGc2 - startGc2).Append("},\n");
		sb.Append("  \"gcPauseCount\": ").Append(gcFramesCount).Append(",\n");
		sb.Append("  \"gcPauseMsTotal\": ").Append(F(gcMsSum)).Append(",\n");
		sb.Append("  \"gcPauseMsMax\": ").Append(F(gcMsMax)).Append(",\n");
		sb.Append("  \"ramRssStartKb\": ").Append(GetProcKb(rssStartKb)).Append(",\n");
		sb.Append("  \"ramRssEndKb\": ").Append(GetProcKb(rssEnd)).Append(",\n");
		sb.Append("  \"ramRssPeakKb\": ").Append(GetProcKb(rssPeak)).Append(",\n");
		sb.Append("  \"monoUsedStartBytes\": \"").Append(JsonEscape(monoStart)).Append("\",\n");
		sb.Append("  \"monoUsedEndBytes\": \"").Append(JsonEscape(monoEnd)).Append("\",\n");
		sb.Append("  \"monoReservedEndBytes\": \"").Append(JsonEscape(monoReserved)).Append("\",\n");
		sb.Append("  \"unityAllocatedEndBytes\": \"").Append(JsonEscape(monoUsed)).Append("\",\n");
		sb.Append("  \"load\": {\"titleExitToReadyMs\": ").Append(F(loadTitleToReadyMs)).Append(", \"transitionToReadyMs\": ").Append(F(loadTransitionToReadyMs)).Append(", \"readyRealtime\": ").Append(F(loadReadyRealtime)).Append("},\n");
		sb.Append("  \"game\": {\n");
		sb.Append("    \"start\": {\"curLevel\": ").Append(curLevelStart).Append(", \"agents\": ").Append(agentsCountStart).Append(", \"objectsUpdate\": ").Append(objectsUpdateCountStart).Append(", \"items\": ").Append(itemsCountStart).Append(", \"playerHealth\": ").Append(F(playerHealthStart)).Append(", \"playerHealthMax\": ").Append(F(playerHealthMaxStart)).Append(", \"playerX\": ").Append(F(playerXStart)).Append(", \"playerY\": ").Append(F(playerYStart)).Append(", \"skillLevel\": ").Append(skillLevelStart).Append(", \"skillPoints\": ").Append(skillPointsStart).Append("},\n");
		sb.Append("    \"end\": {\"curLevel\": ").Append(curLevelEnd).Append(", \"agents\": ").Append(agentsEnd).Append(", \"objectsUpdate\": ").Append(objectsUpdateEnd).Append(", \"items\": ").Append(itemsEnd).Append(", \"playerHealth\": ").Append(F(endHealth)).Append(", \"playerHealthMax\": ").Append(F(endHealthMax)).Append(", \"playerX\": ").Append(F(endX)).Append(", \"playerY\": ").Append(F(endY)).Append(", \"skillLevel\": ").Append(skillLevelEnd).Append(", \"skillPoints\": ").Append(skillPointsEnd).Append("}\n");
		sb.Append("  },\n");
		if (altBlocks.Count > 0)
		{
			sb.Append("  \"alternateBlocks\": [\n");
			for (int k = 0; k < altBlocks.Count; k++)
			{
				sb.Append(altBlocks[k]);
				sb.Append(k + 1 < altBlocks.Count ? ",\n" : "\n");
			}
			sb.Append("  ],\n");
		}
		sb.Append("  \"topTimings\": [\n");
		int limit = order.Count;
		for (int k = 0; k < limit; k++)
		{
			int id = order[k];
			sb.Append("    {\"name\": \"").Append(JsonEscape(OfflinePerf.Names[id])).Append("\", \"ms\": ").Append(F(totals[id])).Append(", \"calls\": ").Append(calls[id]).Append(", \"usPerCall\": ").Append(F(calls[id] > 0 ? totals[id] * 1000.0 / calls[id] : 0.0)).Append("}");
			sb.Append(k + 1 < limit ? ",\n" : "\n");
		}
		sb.Append("  ],\n");
		AppendAllocDiag(sb, n, allocSum);
		sb.Append("}\n");
		try
		{
			string dir = Path.GetDirectoryName(outPath);
			if (!string.IsNullOrEmpty(dir))
			{
				Directory.CreateDirectory(dir);
			}
			File.WriteAllText(outPath + ".tmp", sb.ToString());
			if (File.Exists(outPath))
			{
				File.Delete(outPath);
			}
			File.Move(outPath + ".tmp", outPath);
			written = true;
			UnityEngine.Debug.Log("[PerfProbe] DONE " + outPath + " frames=" + n + " fpsAvg=" + F(fpsAvg) + " fps1Low=" + F(fps1Low) + " gcBpf=" + F(n > 0 ? allocSum / n : 0.0) + " worstMs=" + F(worst));
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[PerfProbe] write failed: " + e.Message);
		}
	}

	private static void ApplyHotPathMask(int mask)
	{
		OfflineOptions.SetHotPathMask(mask);
		try
		{
			AgentHitbox[] boxes = UnityEngine.Object.FindObjectsOfType<AgentHitbox>();
			MethodInfo reset = typeof(AgentHitbox).GetMethod("HotAnimResetCache", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
			if (reset != null)
			{
				for (int i = 0; i < boxes.Length; i++)
				{
					if (boxes[i] != null)
					{
						reset.Invoke(boxes[i], null);
					}
				}
			}
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[PerfProbe] hotpath cache reset failed: " + e.Message);
		}
		UnityEngine.Debug.Log("[PerfProbe] HOTPATH mask=" + mask);
	}

	private void FinishAltBlock()
	{
		int start = altBlockStartFrame;
		int n = Math.Max(0, frameCount - start);
		double sum = 0.0;
		double[] sorted = new double[n];
		for (int i = 0; i < n; i++)
		{
			sorted[i] = frames[start + i];
			sum += sorted[i];
		}
		Array.Sort(sorted);
		double avg = n > 0 ? sum / n : 0.0;
		double fpsAvgBlock = sum > 0.0 ? n * 1000.0 / sum : 0.0;
		double p99 = n > 0 ? sorted[Math.Min(n - 1, (int)(n * 0.99))] : 0.0;
		int slowCount = Math.Max(1, (int)Math.Ceiling(n * 0.01));
		double slowSum = 0.0;
		for (int i = Math.Max(0, n - slowCount); i < n; i++)
		{
			slowSum += sorted[i];
		}
		double fps1LowBlock = slowSum > 0.0 ? 1000.0 * slowCount / slowSum : 0.0;
		double[] totalsB = OfflinePerf.GetTotalsCopy();
		long[] callsB = OfflinePerf.GetCallsCopy();
		int[] ids = new int[] { OfflinePerf.UpdateItem, OfflinePerf.AgentLateUpdate, OfflinePerf.UpdateAnim, OfflinePerf.ItemLate };
		StringBuilder sb = new StringBuilder();
		sb.Append("    {\"block\": ").Append(altBlockIndex)
			.Append(", \"mask\": ").Append(OfflineOptions.HotPathMask)
			.Append(", \"arm\": \"").Append(OfflineOptions.HotPathMask == 0 ? "ref" : "opt").Append("\"")
			.Append(", \"frames\": ").Append(n)
			.Append(", \"durationSeconds\": ").Append(F(sum / 1000.0))
			.Append(", \"fpsAvg\": ").Append(F(fpsAvgBlock))
			.Append(", \"fps1Low\": ").Append(F(fps1LowBlock))
			.Append(", \"frameMsAvg\": ").Append(F(avg))
			.Append(", \"frameMsP99\": ").Append(F(p99))
			.Append(", \"timings\": [");
		for (int k = 0; k < ids.Length; k++)
		{
			int id = ids[k];
			if (k > 0)
			{
				sb.Append(", ");
			}
			sb.Append("{\"name\": \"").Append(JsonEscape(OfflinePerf.Names[id])).Append("\", \"ms\": ").Append(F(totalsB[id])).Append(", \"calls\": ").Append(callsB[id]).Append(", \"usPerCall\": ").Append(F(callsB[id] > 0 ? totalsB[id] * 1000.0 / callsB[id] : 0.0)).Append("}");
		}
		sb.Append("]}");
		altBlocks.Add(sb.ToString());
		UnityEngine.Debug.Log("[PerfProbe] ALT block=" + altBlockIndex + " mask=" + OfflineOptions.HotPathMask + " frames=" + n + " fpsAvg=" + F(fpsAvgBlock) + " fps1Low=" + F(fps1LowBlock) + " msAvg=" + F(avg));
	}

	private void Update()
	{
		if (written || finalizing)
		{
			return;
		}
		GameController gc = GameController.gameController;
		if (gc == null)
		{
			return;
		}
		double now = Now();
		bool title = gc.menuGUI != null && gc.menuGUI.titleScreen;
		bool transition = gc.levelTransitioning;
		bool ready = gc.loadCompleteReally && !transition && gc.playerAgent != null && !title;
		if (!title && prevTitle)
		{
			titleExitAt = now;
			UnityEngine.Debug.Log("[PerfProbe] TITLE_EXIT t=" + F(now));
		}
		if (transition && !prevTransition)
		{
			transitionStartAt = now;
			UnityEngine.Debug.Log("[PerfProbe] LEVEL_TRANSITION_START t=" + F(now));
		}
		if (ready && !prevReady)
		{
			readyAt = now;
			if (!loadRecorded)
			{
				loadRecorded = true;
				loadReadyRealtime = now;
				if (titleExitAt >= 0.0)
				{
					loadTitleToReadyMs = (now - titleExitAt) * 1000.0;
				}
				if (transitionStartAt >= 0.0)
				{
					loadTransitionToReadyMs = (now - transitionStartAt) * 1000.0;
				}
				UnityEngine.Debug.Log("[PerfProbe] READY t=" + F(now) + " titleToReadyMs=" + F(loadTitleToReadyMs) + " transitionToReadyMs=" + F(loadTransitionToReadyMs));
			}
		}
		prevTitle = title;
		prevTransition = transition;
		prevReady = ready;
		if (!ready)
		{
			return;
		}
		if (!windowStarted)
		{
			if (now < readyAt + settleSeconds)
			{
				return;
			}
			windowStarted = true;
			windowStartAt = now;
			rssStartKb = GetProcField("VmRSS:");
			try
			{
				monoStart = Profiler.GetMonoUsedSizeLong().ToString(CultureInfo.InvariantCulture);
			}
			catch
			{
				monoStart = "";
			}
			CaptureStartGameState(gc);
			CaptureActiveDiagnostics();
			startCurLevel = curLevelStart;
			sceneStable = true;
			OfflinePerf.Reset();
			gcTotalStart = OfflinePerf.ReadGcTotalBytes();
			startAlloc = (long)gcTotalStart;
			lastAlloc = startAlloc;
			startGc0 = lastGc0 = GC.CollectionCount(0);
			startGc1 = lastGc1 = GC.CollectionCount(1);
			startGc2 = lastGc2 = GC.CollectionCount(2);
			lastWriteTs = Stopwatch.GetTimestamp();
			windowStartTs = lastWriteTs;
			OfflinePerf.Measuring = true;
			if (altSeconds > 0.0)
			{
				altBlockIndex = 0;
				altBlockStartFrame = frameCount;
				altBlockStartAt = now;
				ApplyHotPathMask(altSequence[0]);
			}
			UnityEngine.Debug.Log("[PerfProbe] START t=" + F(now) + " duration=" + durationSeconds.ToString(CultureInfo.InvariantCulture) + (altSeconds > 0.0 ? " alt=" + altSeconds.ToString(CultureInfo.InvariantCulture) : ""));
			return;
		}
		if (OfflinePerf.Measuring)
		{
			long ts = Stopwatch.GetTimestamp();
			double dtMs = (ts - lastWriteTs) * 1000.0 / Stopwatch.Frequency;
			lastWriteTs = ts;
			long allocNow = (long)OfflinePerf.ReadGcTotalBytes();
			long delta = allocNow - lastAlloc;
			lastAlloc = allocNow;
			if (delta < 0)
			{
				delta = 0;
			}
			if (!ready || (gc.sessionDataBig != null && startCurLevel >= 0 && gc.sessionDataBig.curLevel != startCurLevel))
			{
				sceneStable = false;
			}
			int c0 = GC.CollectionCount(0);
			int c1 = GC.CollectionCount(1);
			int c2 = GC.CollectionCount(2);
			bool gcFlag = c0 != lastGc0 || c1 != lastGc1 || c2 != lastGc2;
			lastGc0 = c0;
			lastGc1 = c1;
			lastGc2 = c2;
			if (frameCount < MaxFrames)
			{
				frames[frameCount] = dtMs;
				allocFrames[frameCount] = delta;
				gcFlags[frameCount] = gcFlag;
				if (gcFlag)
				{
					gcFrames[frameCount] = dtMs;
				}
				frameCount++;
			}
			if (altSeconds > 0.0 && now >= altBlockStartAt + altSeconds && now < windowStartAt + durationSeconds)
			{
				FinishAltBlock();
				altBlockIndex++;
				ApplyHotPathMask(altSequence[altBlockIndex % altSequence.Length]);
				altBlockStartAt = now;
				altBlockStartFrame = frameCount;
				OfflinePerf.Reset();
			}
			if (now >= windowStartAt + durationSeconds)
			{
				if (altSeconds > 0.0)
				{
					FinishAltBlock();
				}
				OfflinePerf.Measuring = false;
				gcTotalEnd = OfflinePerf.ReadGcTotalBytes();
				finalizing = true;
				WriteResult(gc);
				finalizing = false;
			}
		}
	}
}

[DefaultExecutionOrder(-30000)]
public class OfflinePerfPhaseEarly : MonoBehaviour
{
	private void Update()
	{
		OfflinePerf.DiagUpdateStart();
	}

	private void LateUpdate()
	{
		OfflinePerf.DiagLateStart();
	}

	private void FixedUpdate()
	{
		OfflinePerf.DiagFixedStart();
	}
}

[DefaultExecutionOrder(30000)]
public class OfflinePerfPhaseLate : MonoBehaviour
{
	private void Update()
	{
		OfflinePerf.DiagUpdateEnd();
	}

	private void LateUpdate()
	{
		OfflinePerf.DiagLateEnd();
	}

	private void FixedUpdate()
	{
		OfflinePerf.DiagFixedEnd();
	}
}
