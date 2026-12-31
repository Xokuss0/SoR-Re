using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>
/// Frame-time probe for on-device Android measurements (FPS, 1 % low).
/// Inactive unless the file "fpsprobe.on" exists in OfflineSaveStore.DataRoot
/// (or the environment variable SOR_FPSPROBE=1 is set, desktop tests only).
/// Optional file "fpsprobe.seconds" gives the measure duration in seconds (default 30).
/// It waits for real gameplay, skips a 3 s settle window, records Time.unscaledDeltaTime,
/// writes "fpsprobe-result.json" in the same folder and removes the trigger file.
/// </summary>
public class OfflineFpsProbe : MonoBehaviour
{
	private const float DefaultSeconds = 30f;
	private const float SettleSeconds = 3f;
	private bool armed;
	private bool measuring;
	private float settleLeft;
	private float elapsed;
	private float checkTimer;
	private float durationSeconds = DefaultSeconds;
	private string root;
	private string flagPath;
	private string secondsPath;
	private string resultPath;
	private List<float> frames = new List<float>(8192);
	private string lastError = "";

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
	private static void Boot()
	{
		try
		{
			bool mobile = Application.isMobilePlatform || Application.platform == RuntimePlatform.Android;
			bool forced = Environment.GetEnvironmentVariable("SOR_FPSPROBE") == "1";
			if (!mobile && !forced)
			{
				return;
			}
			if (GameObject.Find("OfflineFpsProbe") != null)
			{
				return;
			}
			GameObject go = new GameObject("OfflineFpsProbe");
			UnityEngine.Object.DontDestroyOnLoad(go);
			go.AddComponent<OfflineFpsProbe>();
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[FpsProbe] boot failed: " + e.Message);
		}
	}

	private void EnsurePaths()
	{
		if (root != null)
		{
			return;
		}
		root = OfflineSaveStore.DataRoot;
		flagPath = Path.Combine(root, "fpsprobe.on");
		secondsPath = Path.Combine(root, "fpsprobe.seconds");
		resultPath = Path.Combine(root, "fpsprobe-result.json");
	}

	private static string Env(string name, string fallback)
	{
		string v = Environment.GetEnvironmentVariable(name);
		return string.IsNullOrEmpty(v) ? fallback : v;
	}

	private bool IsGameplay(GameController gc)
	{
		if (gc == null || gc.playerControl == null || gc.mainGUI == null || gc.mainGUI.menuGUI == null)
		{
			return false;
		}
		if (!gc.loadCompleteReally)
		{
			return false;
		}
		if (gc.mainGUI.menuGUI.titleScreen || gc.mainGUI.menuGUI.onMenu)
		{
			return false;
		}
		if (gc.mainGUI.openedCharacterSelect || gc.mainGUI.openedCharacterCreation)
		{
			return false;
		}
		Agent a = (gc.playerControl.player != null && gc.playerControl.player.Length > 0) ? gc.playerControl.player[0] : null;
		return a != null && !a.dead;
	}

	private void Update()
	{
		try
		{
			EnsurePaths();
			if (!armed && !measuring)
			{
				checkTimer -= Time.unscaledDeltaTime;
				if (checkTimer > 0f)
				{
					return;
				}
				checkTimer = 0.5f;
				bool forced = Env("SOR_FPSPROBE", "") == "1";
				if (!forced && !File.Exists(flagPath))
				{
					return;
				}
				durationSeconds = DefaultSeconds;
				try
				{
					if (File.Exists(secondsPath))
					{
						double parsed;
						if (double.TryParse(File.ReadAllText(secondsPath).Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out parsed) && parsed >= 3.0 && parsed <= 600.0)
						{
							durationSeconds = (float)parsed;
						}
					}
				}
				catch
				{
				}
				if (forced && !string.IsNullOrEmpty(Env("SOR_FPSPROBE_SECONDS", "")))
				{
					double parsed;
					if (double.TryParse(Env("SOR_FPSPROBE_SECONDS", ""), NumberStyles.Float, CultureInfo.InvariantCulture, out parsed) && parsed >= 3.0 && parsed <= 600.0)
					{
						durationSeconds = (float)parsed;
					}
				}
				frames.Clear();
				elapsed = 0f;
				settleLeft = SettleSeconds;
				armed = true;
				lastError = "";
				UnityEngine.Debug.Log("[FpsProbe] armed, duration=" + durationSeconds.ToString(CultureInfo.InvariantCulture));
				return;
			}
			if (!armed)
			{
				return;
			}
			GameController gc = GameController.gameController;
			if (!measuring)
			{
				if (!IsGameplay(gc))
				{
					return;
				}
				settleLeft -= Time.unscaledDeltaTime;
				if (settleLeft <= 0f)
				{
					measuring = true;
					elapsed = 0f;
					UnityEngine.Debug.Log("[FpsProbe] measuring");
				}
				return;
			}
			if (!IsGameplay(gc))
			{
				Finish(gc, false);
				return;
			}
			float dt = Time.unscaledDeltaTime;
			if (dt > 0f && dt < 1f)
			{
				frames.Add(dt);
				elapsed += dt;
			}
			if (elapsed >= durationSeconds)
			{
				Finish(gc, true);
			}
		}
		catch (Exception e)
		{
			lastError = e.Message;
			UnityEngine.Debug.LogWarning("[FpsProbe] error: " + lastError);
			Finish(null, false);
		}
	}

	private void Finish(GameController gc, bool complete)
	{
		armed = false;
		measuring = false;
		try
		{
			int n = frames.Count;
			double sum = 0.0;
			float maxDt = 0f;
			for (int i = 0; i < n; i++)
			{
				sum += frames[i];
				if (frames[i] > maxDt)
				{
					maxDt = frames[i];
				}
			}
			float[] sorted = frames.ToArray();
			Array.Sort(sorted);
			double avgFps = (n > 0 && sum > 0.0) ? n / sum : 0.0;
			double p99Ms = n > 0 ? sorted[Mathf.Min(n - 1, (int)(0.99 * (n - 1)))] * 1000.0 : 0.0;
			double p50Ms = n > 0 ? sorted[n / 2] * 1000.0 : 0.0;
			int lowCount = Mathf.Max(1, n / 100);
			double lowSum = 0.0;
			for (int i = 0; i < lowCount && i < n; i++)
			{
				lowSum += sorted[n - 1 - i];
			}
			double fps1Low = (lowCount > 0 && lowSum > 0.0) ? lowCount / lowSum : 0.0;
			double fpsMin = maxDt > 0f ? 1.0 / maxDt : 0.0;
			int level = -1;
			string levelType = "";
			if (gc != null && gc.sessionDataBig != null)
			{
				level = gc.sessionDataBig.curLevel;
			}
			if (gc != null)
			{
				levelType = gc.levelType ?? "";
			}
			StringBuilder sb = new StringBuilder();
			sb.Append("{\n");
			sb.Append("  \"status\": \"").Append(complete ? "ok" : "interrupted").Append("\",\n");
			sb.Append("  \"complete\": ").Append(complete ? "true" : "false").Append(",\n");
			sb.Append("  \"duration_seconds\": ").Append(elapsed.ToString("0.00", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"frames\": ").Append(n).Append(",\n");
			sb.Append("  \"fps_avg\": ").Append(avgFps.ToString("0.0", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"fps_1_percent_low\": ").Append(fps1Low.ToString("0.0", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"fps_min\": ").Append(fpsMin.ToString("0.0", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"frame_ms_p50\": ").Append(p50Ms.ToString("0.00", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"frame_ms_p99\": ").Append(p99Ms.ToString("0.00", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"frame_ms_max\": ").Append((maxDt * 1000.0).ToString("0.00", CultureInfo.InvariantCulture)).Append(",\n");
			sb.Append("  \"width\": ").Append(Screen.width).Append(",\n");
			sb.Append("  \"height\": ").Append(Screen.height).Append(",\n");
			sb.Append("  \"quality\": \"").Append(JsonEscape(GetQualityName())).Append("\",\n");
			sb.Append("  \"target_frame_rate\": ").Append(Application.targetFrameRate).Append(",\n");
			sb.Append("  \"vsync\": ").Append(QualitySettings.vSyncCount).Append(",\n");
			sb.Append("  \"level\": ").Append(level).Append(",\n");
			sb.Append("  \"level_type\": \"").Append(JsonEscape(levelType)).Append("\",\n");
			sb.Append("  \"device_model\": \"").Append(JsonEscape(SystemInfo.deviceModel)).Append("\",\n");
			sb.Append("  \"processor\": \"").Append(JsonEscape(SystemInfo.processorType)).Append("\",\n");
			sb.Append("  \"unity_version\": \"").Append(JsonEscape(Application.unityVersion)).Append("\",\n");
			sb.Append("  \"error\": \"").Append(JsonEscape(lastError)).Append("\"\n");
			sb.Append("}\n");
			string outPath = resultPath;
			if (Env("SOR_FPSPROBE", "") == "1")
			{
				outPath = Env("SOR_FPSPROBE_OUT", resultPath);
			}
			File.WriteAllText(outPath, sb.ToString());
			UnityEngine.Debug.Log("[FpsProbe] wrote " + outPath + " fpsAvg=" + avgFps.ToString("0.0", CultureInfo.InvariantCulture));
			if (File.Exists(flagPath))
			{
				File.Delete(flagPath);
			}
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[FpsProbe] write failed: " + e.Message);
		}
	}

	private static string GetQualityName()
	{
		try
		{
			string[] names = QualitySettings.names;
			int lvl = QualitySettings.GetQualityLevel();
			if (names != null && lvl >= 0 && lvl < names.Length)
			{
				return names[lvl];
			}
		}
		catch
		{
		}
		return "";
	}

	private static string JsonEscape(string s)
	{
		if (string.IsNullOrEmpty(s))
		{
			return "";
		}
		return s.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ").Replace("\r", " ");
	}
}
