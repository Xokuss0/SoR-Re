using System;
using System.Globalization;
using UnityEngine;

/// <summary>
/// Spectateur de preuve visuelle (profil de build "cam" uniquement, non livre).
/// Recentre la camera du joueur sur un civil choisi (SOR_CAM_AGENT + SOR_CAM_HOME), sans
/// deplacer le joueur, sans changer l'etat du jeu et sans allocation par image.
/// Sonde de preuve optionnelle (SOR_CAM_STATE=1) : ligne [OfflineCam] state ... toutes les
/// 0,2 s (goal, pathing, agentActive, job, position, distance au point de depart, errands).
/// Inactif sans SOR_CAM_AGENT ; jamais injecte dans les builds final ni mesure.
/// </summary>
public class OfflineCam : MonoBehaviour
{
	private static bool booted;

	private static string camAgent;

	private static bool hasHome;

	private static Vector2 camHome;

	private static bool stateLog;

	private GameController gc;

	private Agent follow;

	private bool loggedError;

	private float nextFindAt;

	private float nextStateAt;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
	private static void Boot()
	{
		if (booted)
		{
			return;
		}
		string name = Environment.GetEnvironmentVariable("SOR_CAM_AGENT");
		if (string.IsNullOrEmpty(name))
		{
			return;
		}
		booted = true;
		camAgent = name;
		stateLog = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("SOR_CAM_STATE"));
		string home = Environment.GetEnvironmentVariable("SOR_CAM_HOME");
		if (!string.IsNullOrEmpty(home))
		{
			string[] parts = home.Split(',');
			float x;
			float y;
			if (parts.Length == 2
				&& float.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out x)
				&& float.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out y))
			{
				camHome = new Vector2(x, y);
				hasHome = true;
			}
		}
		GameObject go = new GameObject("OfflineCam");
		UnityEngine.Object.DontDestroyOnLoad(go);
		go.AddComponent<OfflineCam>();
		Debug.Log("[OfflineCam] boot agent=" + camAgent + " home=" + (hasHome ? home : "any"));
	}

	private void FindTarget()
	{
		if (gc == null)
		{
			gc = GameController.gameController;
		}
		if (gc == null || gc.agentList == null)
		{
			return;
		}
		float best = 1.5f;
		Agent found = null;
		for (int i = 0; i < gc.agentList.Count; i++)
		{
			Agent a = gc.agentList[i];
			if (a == null || a.dead || a.isPlayer != 0)
			{
				continue;
			}
			if (a.agentName != camAgent)
			{
				continue;
			}
			if (!hasHome)
			{
				found = a;
				break;
			}
			float d = Vector2.Distance(new Vector2(a.tr.position.x, a.tr.position.y), camHome);
			if (d <= best)
			{
				best = d;
				found = a;
			}
		}
		if (found != null)
		{
			follow = found;
			Debug.Log("[OfflineCam] follow agent=" + camAgent + "#" + follow.GetInstanceID()
				+ " pos=" + follow.tr.position.x.ToString("0.00", CultureInfo.InvariantCulture)
				+ "," + follow.tr.position.y.ToString("0.00", CultureInfo.InvariantCulture));
		}
	}

	private static string StateFloat(float v)
	{
		return v.ToString("0.00", CultureInfo.InvariantCulture);
	}

	private void LogState()
	{
		if (!stateLog || follow == null)
		{
			return;
		}
		float dx = follow.tr.position.x - follow.startingPosition.x;
		float dy = follow.tr.position.y - follow.startingPosition.y;
		float dHome = Mathf.Sqrt(dx * dx + dy * dy);
		bool brainActive = follow.brain != null && follow.brain.active;
		Debug.Log("[OfflineCam] state t=" + Time.time.ToString("0.000", CultureInfo.InvariantCulture)
			+ " sinceLoad=" + Time.timeSinceLevelLoad.ToString("0.00", CultureInfo.InvariantCulture)
			+ " agent=" + follow.agentName + "#" + follow.GetInstanceID()
			+ " pos=" + StateFloat(follow.tr.position.x) + "," + StateFloat(follow.tr.position.y)
			+ " home=" + StateFloat(follow.startingPosition.x) + "," + StateFloat(follow.startingPosition.y)
			+ " dHome=" + StateFloat(dHome)
			+ " goal=" + follow.mostRecentGoalCode
			+ " pathing=" + follow.pathing
			+ " agentActive=" + (follow.agentActive ? "1" : "0")
			+ " brain=" + (brainActive ? "1" : "0")
			+ " job=" + (follow.job ?? "")
			+ " jobCode=" + follow.jobCode
			+ " errands=" + (OfflineAI.Errands ? "1" : "0")
			+ " inCombat=" + (follow.inCombat ? "1" : "0")
			+ " dead=" + (follow.dead ? "1" : "0"));
	}

	private void LateUpdate()
	{
		try
		{
			if (follow == null)
			{
				if (Time.unscaledTime < nextFindAt)
				{
					return;
				}
				nextFindAt = Time.unscaledTime + 0.25f;
				FindTarget();
				if (follow == null)
				{
					return;
				}
			}
			if (follow.dead)
			{
				follow = null;
				return;
			}
			if (stateLog && Time.unscaledTime >= nextStateAt)
			{
				nextStateAt = Time.unscaledTime + 0.2f;
				LogState();
			}
			if (gc == null)
			{
				gc = GameController.gameController;
			}
			if (gc == null || gc.cameraScript == null || gc.cameraScript.containerTr == null)
			{
				return;
			}
			Vector3 p = follow.tr.position;
			Vector3 c = gc.cameraScript.containerTr.position;
			if (c.x == p.x && c.y == p.y)
			{
				return;
			}
			gc.cameraScript.containerTr.position = new Vector3(p.x, p.y, gc.cameraScript.cameraZPos);
		}
		catch (Exception e)
		{
			if (!loggedError)
			{
				loggedError = true;
				Debug.Log("[OfflineCam] error: " + e.Message);
			}
		}
	}
}
