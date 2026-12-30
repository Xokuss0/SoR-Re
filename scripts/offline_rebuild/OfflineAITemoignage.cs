using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

/// <summary>Step 4: gang alert on witness testimony (sor.ai.temoignage).</summary>
public static partial class OfflineAI
{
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
}
