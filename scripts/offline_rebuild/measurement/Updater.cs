using System.Collections.Generic;
using UnityEngine;

public class Updater : MonoBehaviour
{
	private GameController gc;

	private int onCameraFrame;

	private void Awake()
	{
		gc = GameController.gameController;
	}

	public void FixedUpdate()
	{
		if (!gc.levelTransitioning)
		{
			FixedUpdateAgents();
		}
	}

	public void FixedUpdateAgents()
	{
		List<Agent> agentFixedUpdateList = gc.agentFixedUpdateList;
		for (int i = 0; i < agentFixedUpdateList.Count; i++)
		{
			Agent agent = agentFixedUpdateList[i];
			if (!agent.objectAgent)
			{
				bool skipFixedAi = !gc.multiplayerMode && OfflineOptions.ShouldSkipAi(agent, i);
				try
				{
					{ long __pt37 = OfflinePerf.Begin(); agent.AgentFixedUpdate(); OfflinePerf.End(OfflinePerf.AgentFixedUpdate, __pt37); }
					{ long __pt38 = OfflinePerf.Begin(); agent.combat.FixedUpdateCombat(); OfflinePerf.End(OfflinePerf.FixedCombat, __pt38); }
					if (!skipFixedAi)
					{
						{ long __pt39 = OfflinePerf.Begin(); agent.pathfindingAI.FixedUpdatePathfindingAI(); OfflinePerf.End(OfflinePerf.FixedPath, __pt39); }
					}
				}
				catch
				{
					Debug.LogError("Error in FixedUpdate Agents: " + agent);
				}
			}
		}
	}

	private void Update()
	{
		if (!gc.levelTransitioning && !gc.offlineGameStarting)
		{
			UpdateAgents();
			UpdateObjectReals();
			UpdateItems();
			UpdateOther();
			UpdateInterface();
		}
	}

	public void UpdateLightObstacles()
	{
		float x = gc.cameraScript.tr.position.x;
		float y = gc.cameraScript.tr.position.y;
		for (int i = 0; i < gc.lightObstacles.Count; i++)
		{
			GameObject gameObject = gc.lightObstacles[i];
			Vector2 vector = gc.lightObstaclePositions[i];
			if (vector.x > x - 15f && vector.x < x + 15f && vector.y > y - 12f && vector.y < y + 12f)
			{
				if (!gameObject.activeSelf)
				{
					gc.lightObstacles[i].SetActive(value: true);
				}
			}
			else if (gameObject.activeSelf)
			{
				gc.lightObstacles[i].SetActive(value: false);
			}
		}
	}

	public void UpdateAgents()
	{
		List<Agent> agentList = gc.agentList;
		if (onCameraFrame == 0)
		{
			onCameraFrame = 1;
		}
		else
		{
			onCameraFrame = 0;
		}
		for (int i = 0; i < agentList.Count; i++)
		{
			Agent agent = agentList[i];
			bool skipAi = !gc.multiplayerMode && OfflineOptions.ShouldSkipAi(agent, i);
			if (agent.objectAgent)
			{
				continue;
			}
			try
			{
				if (onCameraFrame == 1)
				{
					try
					{
						{ long __pt107 = OfflinePerf.Begin(); agent.AgentOnCamera(); OfflinePerf.End(OfflinePerf.AgentOnCamera, __pt107); }
					}
					catch
					{
						agent.onCamera = true;
					}
					if (agent.onCamera && !agent.wasOnCamera)
					{
						agent.wasOnCamera = true;
						agent.agentHitboxScript.headAnim.enabled = true;
						agent.agentHitboxScript.armsAnim.enabled = true;
						agent.agentHitboxScript.legsAnim.enabled = true;
						agent.agentHitboxScript.MustRefresh();
						if (!agent.onCameraOnce)
						{
							agent.OnCameraFirstTime();
						}
					}
					else if (!agent.onCamera && agent.wasOnCamera)
					{
						agent.wasOnCamera = false;
						agent.agentHitboxScript.headAnim.enabled = false;
						agent.agentHitboxScript.armsAnim.enabled = false;
						agent.agentHitboxScript.legsAnim.enabled = false;
						agent.reenabledRendererHead = false;
						agent.reenabledRendererArm1 = false;
						agent.reenabledRendererArm2 = false;
						agent.reenabledRendererLeg1 = false;
						agent.reenabledRendererLeg2 = false;
					}
					if (agent.onCamera && agent.agentHitboxScript.agentSpriteRendererList.Count > 0)
					{
						if (!agent.reenabledRendererHead && agent.agentHitboxScript.agentSpriteRendererList[4].isVisible)
						{
							agent.agentHitboxScript.agentSpriteRendererList[4].enabled = false;
							agent.agentHitboxScript.agentSpriteRendererList[4].enabled = true;
							agent.reenabledRendererHead = true;
						}
						if (!agent.reenabledRendererArm1 && agent.agentHitboxScript.agentSpriteRendererList[6].isVisible)
						{
							agent.agentHitboxScript.agentSpriteRendererList[6].enabled = false;
							agent.agentHitboxScript.agentSpriteRendererList[6].enabled = true;
							agent.reenabledRendererArm1 = true;
						}
						if (!agent.reenabledRendererArm2 && agent.agentHitboxScript.agentSpriteRendererList[7].isVisible)
						{
							agent.agentHitboxScript.agentSpriteRendererList[7].enabled = false;
							agent.agentHitboxScript.agentSpriteRendererList[7].enabled = true;
							agent.reenabledRendererArm2 = true;
						}
						if (!agent.reenabledRendererLeg1 && agent.agentHitboxScript.agentSpriteRendererList[10].isVisible)
						{
							agent.agentHitboxScript.agentSpriteRendererList[10].enabled = false;
							agent.agentHitboxScript.agentSpriteRendererList[10].enabled = true;
							agent.reenabledRendererLeg1 = true;
						}
						if (!agent.reenabledRendererLeg2 && agent.agentHitboxScript.agentSpriteRendererList[11].isVisible)
						{
							agent.agentHitboxScript.agentSpriteRendererList[11].enabled = false;
							agent.agentHitboxScript.agentSpriteRendererList[11].enabled = true;
							agent.reenabledRendererLeg2 = true;
						}
					}
				}
				try
				{
					{ long __pt173 = OfflinePerf.Begin(); agent.statusEffects.StatusEffectsUpdate(); OfflinePerf.End(OfflinePerf.StatusEffects, __pt173); }
				}
				catch
				{
					Debug.LogError("Error in StatusEffectsUpdate: " + agent);
				}
				if (agent.brain.active || agent.dead || !gc.serverPlayer)
				{
					if (!skipAi)
					{
					try
					{
						{ long __pt183 = OfflinePerf.Begin(); agent.AgentUpdate(); OfflinePerf.End(OfflinePerf.AgentUpdate, __pt183); }
					}
					catch
					{
						Debug.LogError("Error in AgentUpdate: " + agent);
					}
					}
					if (gc.loadComplete && !agent.oma.notReadyToEnterLevel)
					{
						try
						{
							{ long __pt193 = OfflinePerf.Begin(); agent.melee.meleeHitbox.MeleeHitboxUpdate(); OfflinePerf.End(OfflinePerf.MeleeHitbox, __pt193); }
						}
						catch
						{
							Debug.LogError("Error in MeleeHitboxUpdate: " + agent);
						}
					}
				}
				if (agent.brain.active)
				{
					{ long __pt203 = OfflinePerf.Begin(); agent.relationships.UpdateRelationships(); OfflinePerf.End(OfflinePerf.Relationships, __pt203); }
					if (gc.loadComplete && !agent.oma.notReadyToEnterLevel)
					{
						try
						{
							{ long __pt208 = OfflinePerf.Begin(); agent.gun.GunUpdate(); OfflinePerf.End(OfflinePerf.GunUpdate, __pt208); }
						}
						catch
						{
							Debug.LogError("Error in GunUpdate: " + agent);
						}
					}
					if (!agent.objectAgent && !skipAi)
					{
						{ long __pt217 = OfflinePerf.Begin(); agent.pathfindingAI.UpdatePathfindingAI(); OfflinePerf.End(OfflinePerf.PathfindingAI, __pt217); }
					}
					try
					{
						{ long __pt221 = OfflinePerf.Begin(); agent.combat.UpdateCombat(); OfflinePerf.End(OfflinePerf.UpdateCombat, __pt221); }
					}
					catch
					{
						Debug.LogError("Error in UpdateCombat: " + agent);
					}
					{ long __pt227 = OfflinePerf.Begin(); agent.goalDetails.UpdateGoalDetails(); OfflinePerf.End(OfflinePerf.GoalDetails, __pt227); }
				}
				if (agent.agentHealthBarIsActive)
				{
					try
					{
						{ long __pt233 = OfflinePerf.Begin(); agent.agentHealthBar.UpdateAgentHealthBar(); OfflinePerf.End(OfflinePerf.AgentHealthBar, __pt233); }
					}
					catch
					{
						Debug.LogError("Error in UpdateAgentHealthBar: " + agent);
					}
				}
				if ((agent.onCamera || agent.agentHitboxScript.mustRefresh) && !agent.objectAgent)
				{
					try
					{
						{ long __pt244 = OfflinePerf.Begin(); agent.agentHitboxScript.UpdateAnim(); OfflinePerf.End(OfflinePerf.UpdateAnim, __pt244); }
					}
					catch
					{
						Debug.LogError("Error in UpdateAnim: " + agent);
					}
				}
				if (agent.hasDanger)
				{
					DangerChecks(agent);
				}
				if (gc.multiplayerMode)
				{
					try
					{
						agent.objectMult.UpdateObjectMult();
					}
					catch
					{
						Debug.LogError("Error in UpdateObjectMult: " + agent);
					}
					try
					{
						agent.objectMultPlayfield.UpdateObjectMultPlayfield();
					}
					catch
					{
						Debug.LogError("Error in UpdateObjectMultPlayfield: " + agent);
					}
					if (agent.updateNetworkVisibilityPlayer)
					{
						agent.objectMultAgent.UpdateNetworkVisibilityPlayer();
					}
				}
			}
			catch
			{
				Debug.LogError("Error in Update Agents: " + agent);
			}
		}
	}

	public void DangerChecks(Agent myAgent)
	{
		if (!myAgent.dangerWasEnabled)
		{
			if (myAgent.brain.active)
			{
				myAgent.dangerWasEnabled = true;
			}
		}
		else if (myAgent.dangerWasEnabled && !myAgent.brain.active)
		{
			myAgent.dangerWasEnabled = false;
		}
	}

	public void UpdateObjectReals()
	{
		List<ObjectReal> objectRealListUpdate = gc.objectRealListUpdate;
		for (int i = 0; i < objectRealListUpdate.Count; i++)
		{
			try
			{
				{ long __pt308 = OfflinePerf.Begin(); objectRealListUpdate[i].ObjectUpdate(); OfflinePerf.End(OfflinePerf.ObjectUpdate, __pt308); }
			}
			catch
			{
				Debug.LogError("Error in Update ObjectReals (1): " + objectRealListUpdate[i]);
			}
		}
		if (!gc.multiplayerMode)
		{
			return;
		}
		List<ObjectReal> objectRealList = gc.objectRealList;
		for (int j = 0; j < objectRealList.Count; j++)
		{
			ObjectReal objectReal = objectRealList[j];
			try
			{
				if (!objectReal.notRealObject)
				{
					objectReal.objectMultPlayfield.UpdateObjectMultPlayfield();
				}
			}
			catch
			{
				Debug.LogError("Error in Update ObjectReals (2): " + objectReal);
			}
		}
	}

	public void UpdateItems()
	{
		if (!gc.loadComplete)
		{
			return;
		}
		List<Item> itemList = gc.itemList;
		for (int i = 0; i < itemList.Count; i++)
		{
			Item item = itemList[i];
			try
			{
				try
				{
					{ long __pt351 = OfflinePerf.Begin(); item.ItemOnCamera(); OfflinePerf.End(OfflinePerf.ItemOnCamera, __pt351); }
				}
				catch
				{
					item.onCamera = true;
				}
				{ long __pt357 = OfflinePerf.Begin(); item.UpdateItem(); OfflinePerf.End(OfflinePerf.UpdateItem, __pt357); }
				if (gc.multiplayerMode)
				{
					item.objectMultPlayfield.UpdateObjectMultPlayfield();
				}
			}
			catch
			{
				Debug.LogError("Error in Update Items: " + item);
			}
		}
		List<Item> wreckageList = gc.wreckageList;
		for (int j = 0; j < wreckageList.Count; j++)
		{
			Item item2 = wreckageList[j];
			try
			{
				{ long __pt374 = OfflinePerf.Begin(); item2.ItemOnCamera(); OfflinePerf.End(OfflinePerf.ItemOnCamera, __pt374); }
				{ long __pt375 = OfflinePerf.Begin(); item2.UpdateItem(); OfflinePerf.End(OfflinePerf.UpdateItem, __pt375); }
			}
			catch
			{
			}
		}
	}

	public void UpdateOther()
	{
		List<SoundHelper> soundHelperList = gc.soundHelperList;
		for (int i = 0; i < soundHelperList.Count; i++)
		{
			SoundHelper soundHelper = soundHelperList[i];
			try
			{
				{ long __pt391 = OfflinePerf.Begin(); soundHelper.UpdateSoundHelper(); OfflinePerf.End(OfflinePerf.SoundHelper, __pt391); }
			}
			catch
			{
				Debug.LogError("Error in Update Sound Helpers: " + soundHelper);
			}
		}
		List<Danger> dangerList = gc.dangerList;
		for (int j = 0; j < dangerList.Count; j++)
		{
			Danger danger = dangerList[j];
			try
			{
				{ long __pt404 = OfflinePerf.Begin(); danger.UpdateDanger(); OfflinePerf.End(OfflinePerf.Danger, __pt404); }
			}
			catch
			{
				Debug.LogError("Error in Update Dangers: " + danger);
			}
		}
		List<Noise> noiseList = gc.noiseList;
		for (int k = 0; k < noiseList.Count; k++)
		{
			Noise noise = noiseList[k];
			try
			{
				{ long __pt417 = OfflinePerf.Begin(); noise.UpdateNoise(); OfflinePerf.End(OfflinePerf.Noise, __pt417); }
			}
			catch
			{
				Debug.LogError("Error in Update Noises: " + noise);
			}
		}
		List<Fire> firesList = gc.firesList;
		for (int l = 0; l < firesList.Count; l++)
		{
			try
			{
				{ long __pt429 = OfflinePerf.Begin(); firesList[l].UpdateFire(); OfflinePerf.End(OfflinePerf.Fire, __pt429); }
			}
			catch
			{
				Debug.LogError("Error in Update Fires: " + firesList[l]);
			}
		}
		List<Gas> gasesList = gc.gasesList;
		for (int m = 0; m < gasesList.Count; m++)
		{
			try
			{
				{ long __pt441 = OfflinePerf.Begin(); gasesList[m].UpdateGas(); OfflinePerf.End(OfflinePerf.Gas, __pt441); }
			}
			catch
			{
				Debug.LogError("Error in Update Gases: " + gasesList[m]);
			}
		}
	}

	public void UpdateInterface()
	{
		List<Agent> playerAgentList = gc.playerAgentList;
		for (int i = 0; i < playerAgentList.Count; i++)
		{
			Agent agent = playerAgentList[i];
			// P2P: skip destroyed player agents during disconnect/menu transition
			if (agent == null || agent.tr == null || !agent.localPlayer)
			{
				continue;
			}
			if (agent.worldSpaceGUI != null)
			{
				{ long __pt463 = OfflinePerf.Begin(); agent.worldSpaceGUI.WorldSpaceGUIUpdate(); OfflinePerf.End(OfflinePerf.WorldSpaceGUI, __pt463); }
			}
			if (agent.mainGUI != null)
			{
				{ long __pt467 = OfflinePerf.Begin(); agent.mainGUI.MainGUIUpdate(); OfflinePerf.End(OfflinePerf.MainGUI, __pt467); }
			}
			if (agent.interactionHelper != null)
			{
				{ long __pt471 = OfflinePerf.Begin(); agent.interactionHelper.UpdateInteractionHelper(); OfflinePerf.End(OfflinePerf.InteractionHelper, __pt471); }
			}
			if (agent.healthBar != null)
			{
				{ long __pt475 = OfflinePerf.Begin(); agent.healthBar.UpdateHealthBar(); OfflinePerf.End(OfflinePerf.HealthBar, __pt475); }
			}
			if (agent.skillBar != null)
			{
				{ long __pt479 = OfflinePerf.Begin(); agent.skillBar.UpdateSkillBar(); OfflinePerf.End(OfflinePerf.SkillBar, __pt479); }
			}
		}
		List<WeaponSelectImage> weaponSelectImageList = gc.weaponSelectImageList;
		for (int j = 0; j < weaponSelectImageList.Count; j++)
		{
			{ long __pt485 = OfflinePerf.Begin(); weaponSelectImageList[j].UpdateWeaponSelectImage(); OfflinePerf.End(OfflinePerf.WeaponSelect, __pt485); }
		}
		{ long __pt487 = OfflinePerf.Begin(); gc.stats.UpdateStats(); OfflinePerf.End(OfflinePerf.Stats, __pt487); }
		{ long __pt488 = OfflinePerf.Begin(); gc.fpsCounter.UpdateFPSCounter(); OfflinePerf.End(OfflinePerf.FpsCounter, __pt488); }
		{ long __pt489 = OfflinePerf.Begin(); gc.cinematics.CinematicsUpdate(); OfflinePerf.End(OfflinePerf.Cinematics, __pt489); }
		{ long __pt490 = OfflinePerf.Begin(); gc.timer.UpdateTimer(); OfflinePerf.End(OfflinePerf.Timer, __pt490); }
	}

	private void LateUpdate()
	{
		if (!gc.levelTransitioning)
		{
			LateUpdateInterface();
			LateUpdateAgents();
			LateUpdateObjectReals();
			LateUpdateItems();
			LateUpdateOther();
		}
	}

	public void LateUpdateAgents()
	{
		List<Agent> agentList = gc.agentList;
		for (int i = 0; i < agentList.Count; i++)
		{
			Agent agent = agentList[i];
			try
			{
				if (agent.tickEndDamage > 0)
				{
					agent.TickEndDamage();
				}
				if (agent.useQuickEscapeTeleporter)
				{
					agent.statusEffects.UseQuickEscapeTeleporter(isEndOfFrame: true);
					agent.useQuickEscapeTeleporter = false;
				}
				if (agent.brain.active || agent.dead || agent.frozen || agent.oma.mindControlled || agent.agentHitboxScript.mustRefresh || !gc.serverPlayer)
				{
					{ long __pt524 = OfflinePerf.Begin(); agent.AgentLateUpdate(); OfflinePerf.End(OfflinePerf.AgentLateUpdate, __pt524); }
				}
				if (!agent.objectAgent)
				{
					if ((agent.onCamera || gc.multiplayerMode) && gc.loadComplete && !agent.oma.notReadyToEnterLevel)
					{
						{ long __pt530 = OfflinePerf.Begin(); agent.melee.MeleeLateUpdate(); OfflinePerf.End(OfflinePerf.MeleeLate, __pt530); }
						{ long __pt531 = OfflinePerf.Begin(); agent.gun.GunLateUpdate(); OfflinePerf.End(OfflinePerf.GunLate, __pt531); }
					}
					if (agent.onCamera)
					{
						{ long __pt535 = OfflinePerf.Begin(); agent.combat.LateUpdateCombat(); OfflinePerf.End(OfflinePerf.LateCombat, __pt535); }
						{ long __pt536 = OfflinePerf.Begin(); agent.objectSprite.LateUpdateObjectSprite(); OfflinePerf.End(OfflinePerf.AgentSpriteLate, __pt536); }
					}
					if (agent.agentHealthBarIsActive)
					{
						{ long __pt540 = OfflinePerf.Begin(); agent.agentHealthBar.LateUpdateAgentHealthBar(); OfflinePerf.End(OfflinePerf.HealthBarLate, __pt540); }
					}
					if (gc.streamingWorld && agent.isPlayer == 0)
					{
						{ long __pt544 = OfflinePerf.Begin(); agent.StreamingWanderUpdate(); OfflinePerf.End(OfflinePerf.StreamingWander, __pt544); }
					}
				}
			}
			catch
			{
				Debug.LogError("Error in LateUpdate Agents: " + agent);
			}
		}
	}

	public void LateUpdateObjectReals()
	{
		List<ObjectReal> objectRealListLateUpdate = gc.objectRealListLateUpdate;
		for (int i = 0; i < objectRealListLateUpdate.Count; i++)
		{
			ObjectReal objectReal = objectRealListLateUpdate[i];
			try
			{
				{ long __pt563 = OfflinePerf.Begin(); objectReal.ObjectLateUpdate(); OfflinePerf.End(OfflinePerf.ObjectLate, __pt563); }
			}
			catch
			{
				Debug.LogError("Error in LateUpdate ObjectReals (1): " + objectReal);
			}
		}
		List<ObjectReal> objectRealListActive = gc.objectRealListActive;
		for (int j = 0; j < objectRealListActive.Count; j++)
		{
			ObjectReal objectReal2 = objectRealListActive[j];
			try
			{
				try
				{
					{ long __pt578 = OfflinePerf.Begin(); objectReal2.ObjectRealOnCamera(); OfflinePerf.End(OfflinePerf.ObjectRealOnCamera, __pt578); }
				}
				catch
				{
					objectReal2.onCamera = true;
				}
				if (objectReal2.tickEndDamage > 0 || objectReal2.shotgunHitsThisTick)
				{
					objectReal2.TickEndDamage();
				}
				if ((!objectReal2.notRealObject && objectReal2.onCamera) || objectReal2.destroying)
				{
					{ long __pt590 = OfflinePerf.Begin(); objectReal2.objectSprite.LateUpdateObjectSprite(); OfflinePerf.End(OfflinePerf.ObjectSpriteLate, __pt590); }
				}
			}
			catch
			{
				Debug.LogError("Error in LateUpdate ObjectReals (2):  " + objectReal2);
			}
		}
		List<ObjectSprite> extraObjectSprites = gc.extraObjectSprites;
		for (int k = 0; k < extraObjectSprites.Count; k++)
		{
			ObjectSprite objectSprite = extraObjectSprites[k];
			try
			{
				if (objectSprite.objectReal.onCamera)
				{
					{ long __pt606 = OfflinePerf.Begin(); objectSprite.LateUpdateObjectSprite(); OfflinePerf.End(OfflinePerf.ObjectSpriteLate, __pt606); }
				}
			}
			catch
			{
				Debug.LogError("Error in LateUpdate ObjectReals (3): " + objectSprite);
			}
		}
	}

	public void LateUpdateItems()
	{
		List<Item> itemList = gc.itemList;
		for (int i = 0; i < itemList.Count; i++)
		{
			Item item = itemList[i];
			try
			{
				{ long __pt624 = OfflinePerf.Begin(); item.ItemLateUpdate(); OfflinePerf.End(OfflinePerf.ItemLate, __pt624); }
				{ long __pt625 = OfflinePerf.Begin(); item.movement.LateUpdateMovement(); OfflinePerf.End(OfflinePerf.MovementLate, __pt625); }
				if (item.onCamera)
				{
					{ long __pt628 = OfflinePerf.Begin(); item.objectSprite.LateUpdateObjectSprite(); OfflinePerf.End(OfflinePerf.ItemSpriteLate, __pt628); }
				}
			}
			catch
			{
				Debug.LogError("Error in LateUpdate Items: " + item);
			}
		}
		bool flag = false;
		List<Item> wreckageList = gc.wreckageList;
		for (int j = 0; j < wreckageList.Count; j++)
		{
			Item item2 = wreckageList[j];
			try
			{
				{ long __pt643 = OfflinePerf.Begin(); item2.ItemLateUpdate(); OfflinePerf.End(OfflinePerf.ItemLate, __pt643); }
			}
			catch
			{
				flag = true;
			}
			try
			{
				{ long __pt651 = OfflinePerf.Begin(); item2.movement.LateUpdateMovement(); OfflinePerf.End(OfflinePerf.MovementLate, __pt651); }
			}
			catch
			{
				flag = true;
			}
			try
			{
				if (item2.onCamera && gc.serverPlayer)
				{
					{ long __pt661 = OfflinePerf.Begin(); item2.objectSprite.LateUpdateObjectSprite(); OfflinePerf.End(OfflinePerf.ItemSpriteLate, __pt661); }
				}
			}
			catch
			{
				flag = true;
			}
		}
		if (!flag)
		{
			return;
		}
		try
		{
			for (int k = 0; k < wreckageList.Count; k++)
			{
				if (wreckageList[k] == null)
				{
					wreckageList.Remove(wreckageList[k]);
					break;
				}
			}
		}
		catch
		{
		}
	}

	public void LateUpdateOther()
	{
		List<Bullet> bulletList = gc.bulletList;
		for (int i = 0; i < bulletList.Count; i++)
		{
			Bullet bullet = bulletList[i];
			try
			{
				{ long __pt697 = OfflinePerf.Begin(); bullet.LateUpdateBullet(); OfflinePerf.End(OfflinePerf.BulletLate, __pt697); }
			}
			catch
			{
				Debug.LogError("Error in LateUpdate Bullets: " + bullet);
			}
		}
		List<Gas> gasesList = gc.gasesList;
		for (int j = 0; j < gasesList.Count; j++)
		{
			try
			{
				{ long __pt709 = OfflinePerf.Begin(); gasesList[j].LateUpdateGas(); OfflinePerf.End(OfflinePerf.GasLate, __pt709); }
			}
			catch
			{
				Debug.LogError("Error in LateUpdate Gases: " + gasesList[j]);
			}
		}
	}

	public void LateUpdateInterface()
	{
		{ long __pt720 = OfflinePerf.Begin(); gc.audioHandler.AudioHandlerLateUpdate(); OfflinePerf.End(OfflinePerf.AudioLate, __pt720); }
		{ long __pt721 = OfflinePerf.Begin(); gc.mouseCursorSet.LateUpdatMouseCursorSet(); OfflinePerf.End(OfflinePerf.MouseCursorLate, __pt721); }
		List<Agent> playerAgentList = gc.playerAgentList;
		for (int i = 0; i < playerAgentList.Count; i++)
		{
			Agent agent = playerAgentList[i];
			if (!agent.localPlayer)
			{
				continue;
			}
			{ long __pt730 = OfflinePerf.Begin(); agent.worldSpaceGUI.WorldSpaceGUILateUpdate(); OfflinePerf.End(OfflinePerf.WorldSpaceGUILate, __pt730); }
			{ long __pt731 = OfflinePerf.Begin(); agent.mainGUI.MainGUILateUpdate(); OfflinePerf.End(OfflinePerf.MainGUILate, __pt731); }
			if (gc.loadComplete)
			{
				{ long __pt734 = OfflinePerf.Begin(); agent.inventory.buffDisplay.LateUpdateBuffDisplay(); OfflinePerf.End(OfflinePerf.BuffDisplayLate, __pt734); }
				{ long __pt735 = OfflinePerf.Begin(); agent.inventory.buffDisplay.weaponSlot.LateUpdateEquippedItemSlot(); OfflinePerf.End(OfflinePerf.EquippedSlotLate, __pt735); }
				{ long __pt736 = OfflinePerf.Begin(); agent.inventory.buffDisplay.moneySlot.LateUpdateMoneySlot(); OfflinePerf.End(OfflinePerf.MoneySlotLate, __pt736); }
				if (agent.mainGUI.openedScrollingMenuPersonal && agent.mainGUI.scrollingMenuPersonalScript.moneySlot.go.activeSelf)
				{
					{ long __pt739 = OfflinePerf.Begin(); agent.mainGUI.scrollingMenuPersonalScript.moneySlot.LateUpdateMoneySlot(); OfflinePerf.End(OfflinePerf.MoneySlotLate, __pt739); }
				}
				int count = agent.inventory.buffDisplay.myArmors.Count;
				if (count > 0)
				{
					{ long __pt744 = OfflinePerf.Begin(); agent.inventory.buffDisplay.myArmors[0].LateUpdateEquippedItemSlot(); OfflinePerf.End(OfflinePerf.EquippedSlotLate, __pt744); }
				}
				if (count > 1)
				{
					{ long __pt748 = OfflinePerf.Begin(); agent.inventory.buffDisplay.myArmors[1].LateUpdateEquippedItemSlot(); OfflinePerf.End(OfflinePerf.EquippedSlotLate, __pt748); }
				}
				if (agent.inventory.buffDisplay.hasSpecialAbility)
				{
					{ long __pt752 = OfflinePerf.Begin(); agent.inventory.buffDisplay.specialAbilitySlot.LateUpdateEquippedItemSlot(); OfflinePerf.End(OfflinePerf.EquippedSlotLate, __pt752); }
				}
			}
		}
		List<WeaponSelectImage> weaponSelectImageList = gc.weaponSelectImageList;
		for (int j = 0; j < weaponSelectImageList.Count; j++)
		{
			try
			{
				if (weaponSelectImageList[j].worldSpaceGUIP.activeSelf)
				{
					{ long __pt763 = OfflinePerf.Begin(); weaponSelectImageList[j].LateUpdateWeaponSelectImage(); OfflinePerf.End(OfflinePerf.WeaponSelectLate, __pt763); }
				}
			}
			catch
			{
				Debug.LogError("Error in LateUpdate WeaponSelectImage: " + weaponSelectImageList[j]);
			}
		}
	}
}
