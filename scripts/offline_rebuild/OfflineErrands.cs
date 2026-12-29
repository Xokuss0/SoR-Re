using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Step 7 "Petites envies des civils" (sor.ai.errands): state and logic extracted from OfflineAI.
/// All mutable state lives in one private State instance; the public surface is Tick, IsActive,
/// Finished and CancelForDisabled (the single cancellation entry point when the option is off).
/// The feature flag itself stays in OfflineAI (PrefErrands / Errands) and is passed to Tick.
/// No field is added to .ssvsave.
/// </summary>
public static class OfflineErrands
{
	private const float ScanInterval = 0.5f;
	private const float Radius = 10f;
	private const float MinDistance = 2.5f;
	private const float FirstMin = 18f;
	private const float FirstMax = 45f;
	private const float CooldownMin = 70f;
	private const float CooldownMax = 160f;
	private const float GlobalGapMin = 18f;
	private const float GlobalGapMax = 35f;
	private const float MaxDuration = 25f;
	private const float ReturnTimeout = 25f;
	private const float ReturnIdleLogDistSq = 6.25f;
	private const float ReturnHomeDistSq = 0.36f;
	private const float StartGraceSeconds = 0.05f;
	// The director is ticked from Agent.AgentUpdate (~0.333 s per tick in the
	// software-rendered session) and a civilian brain can be delayed by its AI
	// offset group or BrainUpdate.slowAIWait. 0.5 s left only one check before
	// aborting valid errands as not_started; wait at least four ticks and 2 s.
	private const float StartTimeoutSeconds = 2.0f;
	private const int StartMinTicks = 4;
	private const float UsedExtraSeconds = 10f;
	private const float MoveTraceInterval = 1f;
	private const int NextClearThreshold = 512;

	// Vanilla jobs used for errands, in random rotation order.
	private static readonly string[] Jobs = new string[] { "UseToilet", "GetDrink", "UseATM", "GetSupplies", "GetDrugs" };
	// UseATM targets: ATMMachine plus the real vending machines (ObjectReal prefabs named like their
	// class; SlotMachine does not set ObjectReal.vendingMachine, hence the explicit list).
	private static readonly string[] UseAtmObjects = new string[] { "ATMMachine", "PawnShopMachine", "AmmoDispenser", "CloneMachine", "SlotMachine", "CapsuleMachine", "LoadoutMachine", "AugmentationBooth" };

	// Encapsulated state: one active errand and one civilian walking back home, both null when idle.
	private sealed class State
	{
		// Per-civilian deadline (Time.time): random first delay, then cooldown after each start.
		public readonly Dictionary<int, float> Next = new Dictionary<int, float>();
		// Civilians that failed with no target in this level: no retry and no skip log until the
		// level changes (or the table overflows).
		public readonly HashSet<int> NoTarget = new HashSet<int>();
		private float LevelSinceLoad = -1f;
		public float NextGlobal;
		public float NextScan;
		public Agent Active;
		public jobType ActiveJob;
		public string TargetName;
		public Vector3 TargetPos;
		public float StartedAt;
		public float LastMoveAt;
		public int StartTicks;
		public bool GoalSeen;
		public bool Used;
		public int Starts;
		public int Uses;
		public int Done;
		public int Aborts;
		public Agent Returning;
		public float FinishedAt;
		public bool ReturnLogged;

		public bool IsActive(Agent agent)
		{
			return agent != null && agent == Active;
		}

		/// <summary>
		/// Single cancellation entry point for the disabled case (!on): abort the active errand
		/// (which begins its return) and drop the return tracking without touching agentActive or
		/// tracing, so GoalIdle finishes the walk home on its own.
		/// </summary>
		public void CancelForDisabled()
		{
			if (Active != null)
			{
				Abort(Active, "disabled");
			}
			if (Returning != null)
			{
				Returning = null;
				ReturnLogged = false;
			}
		}

		private static string Float(float value)
		{
			return value.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture);
		}

		private static jobType JobCode(string jobName)
		{
			switch (jobName)
			{
			case "UseToilet":
				return jobType.UseToilet;
			case "GetDrink":
				return jobType.GetDrink;
			case "UseATM":
				return jobType.UseATM;
			case "GetSupplies":
				return jobType.GetSupplies;
			default:
				return jobType.GetDrugs;
			}
		}

		private static bool ObjectNameAllowed(string jobName, string objectName)
		{
			if (jobName == "UseToilet")
			{
				return objectName == "Toilet";
			}
			for (int i = 0; i < UseAtmObjects.Length; i++)
			{
				if (objectName == UseAtmObjects[i])
				{
					return true;
				}
			}
			return false;
		}

		private void Trace(string kind, Agent agent, string reason)
		{
			if (!OfflineAI.TraceTemoignage)
			{
				return;
			}
			float px = 0f;
			float py = 0f;
			float d = 0f;
			if (agent != null)
			{
				px = agent.tr.position.x;
				py = agent.tr.position.y;
				float dx = px - TargetPos.x;
				float dy = py - TargetPos.y;
				d = Mathf.Sqrt(dx * dx + dy * dy);
			}
			string line = "[OfflineErrands] " + kind
				+ " t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture)
				+ " sinceLoad=" + Time.timeSinceLevelLoad.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)
				+ " agent=" + ((agent != null) ? (agent.agentName + "#" + agent.GetInstanceID()) : "none")
				+ " job=" + ((agent != null) ? agent.job : "")
				+ " target=" + (TargetName ?? "")
				+ " pos=" + Float(px) + "," + Float(py)
				+ " targetPos=" + Float(TargetPos.x) + "," + Float(TargetPos.y)
				+ " d=" + Float(d)
				+ " count=" + Done
				+ " starts=" + Starts
				+ " uses=" + Uses
				+ " aborts=" + Aborts;
			if (reason != null)
			{
				line = line + " reason=" + reason;
			}
			Debug.Log(line);
		}

		private static string ReturnFields(Agent returning, float dHomeSq)
		{
			return "t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture)
				+ " sinceLoad=" + Time.timeSinceLevelLoad.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture)
				+ " agent=" + returning.agentName + "#" + returning.GetInstanceID()
				+ " pos=" + Float(returning.tr.position.x) + "," + Float(returning.tr.position.y)
				+ " home=" + Float(returning.startingPosition.x) + "," + Float(returning.startingPosition.y)
				+ " dHome=" + Float(Mathf.Sqrt(dHomeSq));
		}

		private static bool Eligible(Agent agent)
		{
			if (agent == null || agent.isPlayer != 0 || agent.isMayor || agent.enforcer || agent.firefighter)
			{
				return false;
			}
			if (agent.dead || agent.ghost || agent.objectAgent || agent.disappeared || agent.hologram)
			{
				return false;
			}
			if (agent.brain == null)
			{
				return false;
			}
			if (agent.hasEmployer || agent.employer != null || agent.prisoner != 0)
			{
				return false;
			}
			if (agent.inCombat || agent.inFleeCombat || agent.hasGettingArrestedByAgent || agent.QuestInvolvementFull())
			{
				return false;
			}
			if (agent.sleeping || agent.dizzy || agent.frozen || agent.agentActive || agent.oma.hidden || agent.oma.sittingDir != 0)
			{
				return false;
			}
			if (agent.inhuman || agent.zombified || agent.beast || agent.mechEmpty || agent.mechFilled || agent.investigation != 0 || agent.slaveOwners.Count > 0)
			{
				return false;
			}
			if (agent.agentName == null || agent.relationships == null)
			{
				return false;
			}
			if (agent.jobCode != jobType.None || agent.jobBigCode != jobType.None)
			{
				return false;
			}
			if (agent.mostRecentGoalCode != goalType.Idle && !(agent.mostRecentGoalCode == goalType.None && agent.defaultGoalCode == goalType.Idle))
			{
				return false;
			}
			if (agent.pathing != 0)
			{
				return false;
			}
			if (agent.assignedAgent != null || agent.assignedObject != null)
			{
				return false;
			}
			PathfindingAI pf = agent.pathfindingAI;
			if (pf == null || pf.hasPath)
			{
				return false;
			}
			if (agent.rb != null && agent.rb.velocity.sqrMagnitude > OfflineAI.YieldMoveSpeedSqr)
			{
				return false;
			}
			return true;
		}

		private static bool ObjectAllowed(Agent agent, ObjectReal obj, GameController gc)
		{
			if (gc.tileInfo == null || agent.curTileData == null || obj.curTileData == null)
			{
				return false;
			}
			if (gc.tileInfo.DifferentLockdownZones(agent.curTileData, obj.curTileData))
			{
				return false;
			}
			if (gc.tileInfo.IsIndoors(obj.curPosition))
			{
				for (int i = 0; i < gc.agentList.Count; i++)
				{
					Agent ownerAgent = gc.agentList[i];
					if (ownerAgent == null || ownerAgent == agent)
					{
						continue;
					}
					if (ownerAgent.startingChunk == obj.startingChunk && ownerAgent.ownerID == obj.owner && ownerAgent.oma.modProtectsProperty != 0)
					{
						relStatus rel = ownerAgent.relationships.GetRelCode(agent);
						if ((rel == relStatus.Neutral || rel == relStatus.Annoyed || rel == relStatus.Hostile) && (obj.curTileData.chunkID != agent.curTileData.chunkID || !gc.tileInfo.IsIndoors(agent.curPosition)))
						{
							return false;
						}
					}
				}
			}
			return true;
		}

		private void Release()
		{
			Active = null;
			ActiveJob = jobType.None;
			TargetName = null;
			StartTicks = 0;
			GoalSeen = false;
			Used = false;
		}

		private enum StartResult
		{
			Started,
			NoTarget
		}

		private StartResult TryStart(Agent agent, GameController gc)
		{
			string chosenJob = null;
			ObjectReal chosenObj = null;
			Agent chosenVendor = null;
			float chosenD = 0f;
			string bestJob = "";
			float bestDist = 9999f;
			int startIndex = UnityEngine.Random.Range(0, Jobs.Length);
			for (int i = 0; i < Jobs.Length; i++)
			{
				string jobName = Jobs[(startIndex + i) % Jobs.Length];
				float nearest = 9999f;
				bool objectJob = jobName == "UseToilet" || jobName == "UseATM";
				string wantedVendor = "Bartender";
				if (jobName == "GetSupplies")
				{
					wantedVendor = "Shopkeeper";
				}
				else if (jobName == "GetDrugs")
				{
					wantedVendor = "DrugDealer";
				}
				int candidateCount = objectJob ? gc.objectRealList.Count : gc.agentList.Count;
				for (int j = 0; j < candidateCount; j++)
				{
					ObjectReal obj = null;
					Agent vendor = null;
					Vector3 pos;
					if (objectJob)
					{
						obj = gc.objectRealList[j];
						if (obj == null || obj.destroyed || !obj.functional || obj.tr == null)
						{
							continue;
						}
						if (!ObjectNameAllowed(jobName, obj.objectName))
						{
							continue;
						}
						pos = obj.tr.position;
					}
					else
					{
						vendor = gc.agentList[j];
						if (vendor == null || vendor == agent || vendor.agentName != wantedVendor || vendor.dead || vendor.ghost || vendor.objectAgent || vendor.disappeared || vendor.prisoner != 0 || vendor.startingChunkRealDescription == "DeportationCenter")
						{
							continue;
						}
						relStatus relHere = agent.relationships.GetRelCode(vendor);
						if (relHere == relStatus.Annoyed || relHere == relStatus.Hostile)
						{
							continue;
						}
						relStatus relThere = vendor.relationships.GetRelCode(agent);
						if (relThere == relStatus.Annoyed || relThere == relStatus.Hostile)
						{
							continue;
						}
						pos = vendor.tr.position;
					}
					float dist = Vector2.Distance(agent.tr.position, pos);
					if (dist < nearest)
					{
						nearest = dist;
					}
					if (dist < MinDistance || dist > Radius)
					{
						continue;
					}
					if (chosenJob == jobName && dist >= chosenD)
					{
						continue;
					}
					if (objectJob && !ObjectAllowed(agent, obj, gc))
					{
						continue;
					}
					chosenJob = jobName;
					chosenObj = obj;
					chosenVendor = vendor;
					chosenD = dist;
				}
				if (nearest < bestDist)
				{
					bestDist = nearest;
					bestJob = jobName;
				}
				if (chosenJob != null)
				{
					break;
				}
			}
			if (chosenJob == null)
			{
				if (OfflineAI.TraceTemoignage)
				{
					Debug.Log("[OfflineErrands] skip t=" + Time.time.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + " agent=" + agent.agentName + "#" + agent.GetInstanceID() + " reason=no_target bestJob=" + bestJob + " bestDist=" + Float(bestDist));
				}
				return StartResult.NoTarget;
			}
			Vector3 targetPos = chosenObj != null ? chosenObj.tr.position : chosenVendor.tr.position;
			Active = agent;
			ActiveJob = JobCode(chosenJob);
			TargetName = chosenObj != null ? (chosenObj.objectName + "#" + chosenObj.GetInstanceID()) : (chosenVendor.agentName + "#" + chosenVendor.GetInstanceID());
			TargetPos = targetPos;
			StartedAt = Time.time;
			LastMoveAt = Time.time;
			StartTicks = 0;
			GoalSeen = false;
			Used = false;
			Starts++;
			agent.job = chosenJob;
			agent.jobCode = ActiveJob;
			agent.assignedPos = targetPos;
			agent.assignedObject = chosenObj != null ? chosenObj.playfieldObjectReal : null;
			agent.assignedAgent = chosenVendor != null ? chosenVendor.playfieldObjectAgent : null;
			// Wake the civilian for real: activate its brain, drop any pending slow-AI
			// wait, and force the next BrainUpdate to arbitrate GoalDoJob.
			agent.agentActive = true;
			agent.SetBrainActive(true);
			if (agent.brainUpdate != null)
			{
				agent.brainUpdate.slowAIWait = 0;
				agent.brainUpdate.activeNextUpdate = true;
			}
			Next[agent.GetInstanceID()] = Time.time + UnityEngine.Random.Range(CooldownMin, CooldownMax);
			NextGlobal = Time.time + UnityEngine.Random.Range(GlobalGapMin, GlobalGapMax);
			Trace("start", agent, null);
			return StartResult.Started;
		}

		private void ResetIfLevelChanged()
		{
			float sinceLoad = Time.timeSinceLevelLoad;
			if (LevelSinceLoad >= 0f && sinceLoad < LevelSinceLoad)
			{
				Next.Clear();
				NoTarget.Clear();
			}
			LevelSinceLoad = sinceLoad;
		}

		private void Abort(Agent agent, string reason)
		{
			if (agent == null || agent != Active)
			{
				return;
			}
			Aborts++;
			Trace("abort", agent, reason);
			goalType currentGoal = agent.mostRecentGoalCode;
			bool ours = agent.jobCode == ActiveJob;
			if (ours)
			{
				agent.job = "";
				agent.jobCode = jobType.None;
			}
			if (ours || agent.jobCode == jobType.None)
			{
				agent.assignedPos = Vector3.zero;
				agent.assignedAgent = null;
				agent.assignedObject = null;
			}
			if (ours && !Used && agent.goalDetails != null)
			{
				agent.goalDetails.goalTimer = 0f;
				agent.goalDetails.goalTimer2 = 0f;
			}
			if (ours && (currentGoal == goalType.DoJob || currentGoal == goalType.Idle))
			{
				if (agent.movement != null)
				{
					agent.movement.PathStop();
				}
				agent.pathing = 0;
			}
			if (ours && agent.brainUpdate != null)
			{
				agent.brainUpdate.activeNextUpdate = true;
			}
			if (ours && (currentGoal == goalType.DoJob || currentGoal == goalType.Idle || currentGoal == goalType.None))
			{
				BeginReturn(agent);
			}
			Release();
		}

		public void Finished(Agent agent)
		{
			if (!IsActive(agent))
			{
				return;
			}
			if (Used)
			{
				Done++;
				Trace("done", agent, null);
			}
			else
			{
				Aborts++;
				Trace("abort", agent, "no_use");
			}
			if (agent.jobCode == ActiveJob)
			{
				agent.job = "";
				agent.jobCode = jobType.None;
			}
			agent.assignedPos = Vector3.zero;
			agent.assignedAgent = null;
			agent.assignedObject = null;
			if (agent.brainUpdate != null)
			{
				agent.brainUpdate.activeNextUpdate = true;
			}
			BeginReturn(agent);
			Release();
		}

		private void BeginReturn(Agent agent)
		{
			Returning = agent;
			FinishedAt = Time.time;
			ReturnLogged = false;
		}

		private void Update(Agent agent)
		{
			StartTicks++;
			if (agent.dead || agent.ghost || !agent.gameObject.activeInHierarchy)
			{
				Abort(agent, "dead");
				return;
			}
			if (agent.objectAgent || agent.disappeared || agent.hasEmployer || agent.employer != null || agent.prisoner != 0)
			{
				Abort(agent, "state");
				return;
			}
			if (agent.inCombat || agent.inFleeCombat)
			{
				Abort(agent, "combat");
				return;
			}
			if (agent.QuestInvolvementFull())
			{
				Abort(agent, "quest");
				return;
			}
			goalType currentGoal = agent.mostRecentGoalCode;
			if (currentGoal == goalType.DoJob)
			{
				GoalSeen = true;
			}
			else
			{
				// Tolerated before DoJob shows up: still Idle or never arbitrated (None). After DoJob,
				// only a short Idle bounce within 50 ms of the start is tolerated.
				bool waiting = !GoalSeen && (currentGoal == goalType.Idle || currentGoal == goalType.None);
				bool startGrace = currentGoal == goalType.Idle && Time.time - StartedAt <= StartGraceSeconds;
				if (!waiting && !startGrace)
				{
					Abort(agent, "preempted");
					return;
				}
			}
			if (!GoalSeen && StartTicks >= StartMinTicks && Time.time - StartedAt > StartTimeoutSeconds)
			{
				Abort(agent, "not_started");
				return;
			}
			if (!Used)
			{
				if (agent.assignedObject != null)
				{
					ObjectReal obj = agent.assignedObject;
					if (obj.destroyed || !obj.functional)
					{
						Abort(agent, "target_lost");
						return;
					}
				}
				else
				{
					Agent vendor = agent.assignedAgent;
					if (vendor == null || vendor.dead || vendor.ghost || vendor.objectAgent || vendor.disappeared || vendor.prisoner != 0 || vendor.startingChunkRealDescription == "DeportationCenter")
					{
						Abort(agent, "target_lost");
						return;
					}
					relStatus rel = agent.relationships.GetRelCode(vendor);
					if (rel == relStatus.Annoyed || rel == relStatus.Hostile)
					{
						Abort(agent, "target_hostile");
						return;
					}
				}
				if (Time.time - StartedAt > MaxDuration)
				{
					Abort(agent, "timeout");
					return;
				}
			}
			else if (Time.time - StartedAt > MaxDuration + UsedExtraSeconds)
			{
				Abort(agent, "timeout_used");
				return;
			}
			if (!Used && agent.goalDetails != null && agent.goalDetails.goalTimer > 0f)
			{
				Used = true;
				Uses++;
				Trace("use", agent, null);
			}
			if (!Used && OfflineAI.TraceTemoignage && Time.time - LastMoveAt >= MoveTraceInterval)
			{
				LastMoveAt = Time.time;
				Trace("move", agent, null);
			}
		}

		/// <summary>
		/// State change that ends a return at once: new vanilla job, combat/flee/arrest, quest
		/// involvement, employer/prisoner, objectAgent/disappeared. Returns null while the civilian is
		/// still simply walking home.
		/// </summary>
		private static string ReturnCutReason(Agent agent)
		{
			if (agent.objectAgent || agent.disappeared || agent.hasEmployer || agent.employer != null || agent.prisoner != 0 || agent.hasGettingArrestedByAgent)
			{
				return "state";
			}
			if (agent.inCombat || agent.inFleeCombat)
			{
				return "combat";
			}
			if (agent.QuestInvolvementFull())
			{
				return "quest";
			}
			if (agent.jobCode != jobType.None || agent.jobBigCode != jobType.None || !string.IsNullOrEmpty(agent.job))
			{
				return "job";
			}
			return null;
		}

		/// <summary>
		/// After a finished errand the civilian goes back to its Idle goal and GoalIdle walks it back
		/// to its idle spot (GoalGoGet / another short vanilla goal may run first, e.g. a Hobo picking
		/// up money). While it is not home, keep it simulated (agent.agentActive) so its brain cannot
		/// fall asleep on the way; release it once it is home and idle again (GoalIdle clears
		/// agentActive itself when its path ends), after 25 s at most, or at once when its state
		/// changes (ReturnCutReason: new job, combat, quest...), without waiting for the timeout.
		/// </summary>
		private void ReturnTick()
		{
			Agent returning = Returning;
			if (returning == null)
			{
				return;
			}
			if (returning.dead || returning.ghost || !returning.gameObject.activeInHierarchy)
			{
				Returning = null;
				return;
			}
			float hdx = returning.tr.position.x - returning.startingPosition.x;
			float hdy = returning.tr.position.y - returning.startingPosition.y;
			float dHomeSq = hdx * hdx + hdy * hdy;
			string cut = ReturnCutReason(returning);
			if (cut != null)
			{
				// The civilian moved on (new job, combat, quest...): release it at once and let the
				// vanilla goal handle it; no need to wait for the 25 s timeout.
				returning.agentActive = false;
				if (OfflineAI.TraceTemoignage)
				{
					Debug.Log("[OfflineErrands] return_cut " + ReturnFields(returning, dHomeSq) + " pathing=" + returning.pathing + " count=" + Done + " job=" + returning.job + " reason=" + cut);
				}
				Returning = null;
				return;
			}
			bool idleGoal = returning.mostRecentGoalCode == goalType.Idle;
			if (idleGoal && dHomeSq <= ReturnIdleLogDistSq && !ReturnLogged)
			{
				ReturnLogged = true;
				if (OfflineAI.TraceTemoignage)
				{
					Debug.Log("[OfflineErrands] idle " + ReturnFields(returning, dHomeSq) + " count=" + Done);
				}
			}
			bool home = idleGoal && returning.pathing == 0 && dHomeSq <= ReturnHomeDistSq;
			bool timedOut = Time.time - FinishedAt > ReturnTimeout;
			if (home || timedOut)
			{
				// Home (or out of time): let the normal AI put the civilian back to sleep.
				if (idleGoal)
				{
					returning.agentActive = false;
				}
				if (OfflineAI.TraceTemoignage)
				{
					Debug.Log("[OfflineErrands] " + (home ? "home" : "return_timeout") + " " + ReturnFields(returning, dHomeSq) + " pathing=" + returning.pathing + " count=" + Done);
				}
				Returning = null;
			}
			else
			{
				// Keep the civilian simulated while GoalIdle walks it back to its idle spot (or another
				// short vanilla goal like GoalGoGet runs for a moment): its brain must not sleep yet.
				returning.agentActive = true;
			}
		}

		/// <summary>
		/// Step 7 hook (top of Agent.AgentUpdate, once per agent per frame). Only the local player's
		/// call does anything: a single director, always ticked in single player. Every other agent
		/// returns at once. Fast return when sor.ai.errands is off (vanilla: CancelForDisabled aborts
		/// any active errand and drops the return tracking, then no scan, no state change, no trace
		/// when idle). When on, the director runs the one active errand, or the one civilian walking
		/// back home, else scans the civilian list twice per second (no allocation) and gives a single
		/// idle, living, employer-less civilian (isPlayer == 0, not in combat/flee/quest, goal Idle or
		/// never-arbitrated Idle default, not moving) a rare need: long random delay per civilian, one
		/// errand at a time, per-civilian cooldown, global gap. A civilian that finds no target is
		/// latched in NoTarget for the rest of the level (no retry, no repeated skip log); the latch
		/// resets on level change or when the table overflows. The civilian walks to a real nearby
		/// vanilla target (Toilet, ATMMachine or vending machine PawnShopMachine/AmmoDispenser/CloneMachine/
		/// SlotMachine/CapsuleMachine/LoadoutMachine/AugmentationBooth, Bartender, Shopkeeper, DrugDealer) through the vanilla
		/// goals GoalDoJob + GoalBodyguardedDesire, does its business (GoalDetails.BodyguardedDesireReal),
		/// then GoalIdle walks it back to its idle spot. If the target disappears or becomes invalid, or
		/// the civilian is interrupted, the errand is cleaned up. The walk back home is cut at once
		/// (agentActive released) if the civilian's state changes (new job, combat, quest,
		/// employer/prisoner, despawn), without waiting for the 25 s timeout. No effect on gameplay, no
		/// field added to .ssvsave.
		/// </summary>
		public void Tick(Agent caller, bool enabled)
		{
			if (caller == null || caller.isPlayer == 0)
			{
				return;
			}
			if (!enabled)
			{
				CancelForDisabled();
				return;
			}
			GameController gc = GameController.gameController;
			if (gc == null || !gc.serverPlayer || gc.multiplayerMode || gc.agentList == null || gc.objectRealList == null)
			{
				return;
			}
			ResetIfLevelChanged();
			if (Returning != null)
			{
				ReturnTick();
				if (Returning != null)
				{
					return;
				}
			}
			if (Active != null)
			{
				Update(Active);
				return;
			}
			if (Time.time < NextScan)
			{
				return;
			}
			NextScan = Time.time + ScanInterval;
			for (int i = 0; i < gc.agentList.Count; i++)
			{
				Agent candidate = gc.agentList[i];
				if (!Eligible(candidate))
				{
					continue;
				}
				int id = candidate.GetInstanceID();
				// Already tried without target in this level: no retry and no repeated skip log.
				if (NoTarget.Contains(id))
				{
					continue;
				}
				if (Next.Count > NextClearThreshold)
				{
					Next.Clear();
					NoTarget.Clear();
				}
				float next;
				if (!Next.TryGetValue(id, out next))
				{
					Next[id] = Time.time + UnityEngine.Random.Range(FirstMin, FirstMax);
					continue;
				}
				if (Time.time < next || Time.time < NextGlobal)
				{
					continue;
				}
				if (TryStart(candidate, gc) == StartResult.Started)
				{
					return;
				}
				NoTarget.Add(id);
				Next[id] = Time.time + UnityEngine.Random.Range(CooldownMin, CooldownMax);
			}
		}
	}

	private static readonly State state = new State();

	/// <summary>True while the given agent is the civilian doing the active errand.</summary>
	public static bool IsActive(Agent agent)
	{
		return state.IsActive(agent);
	}

	/// <summary>Called by GoalDetails when the civilian finished the vanilla errand goal.</summary>
	public static void Finished(Agent agent)
	{
		state.Finished(agent);
	}

	/// <summary>Single cancellation entry point for the disabled case (!on).</summary>
	public static void CancelForDisabled()
	{
		state.CancelForDisabled();
	}

	/// <summary>Step 7 hook (top of Agent.AgentUpdate): enabled mirrors OfflineAI.Errands.</summary>
	public static void Tick(Agent caller, bool enabled)
	{
		state.Tick(caller, enabled);
	}
}
