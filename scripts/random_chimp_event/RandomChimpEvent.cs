using System.Collections.Generic;
using UnityEngine;

// In-game integration of the Random Chimp Event v1.0.0 mutators
// (xSikorz/GameBanana 54657), adapted to the game's v99 code without BepInEx
// or RogueLibs.
public static class RandomChimpEvent
{
	public static string GetName(string name, string language)
	{
		bool french = language == "french";
		switch (name)
		{
		case "RandomChimpEvent":
			return french ? "[RCE] Événement chimpanzé aléatoire" : "[RCE] Random Chimp Event";
		case "D_RandomChimpEvent":
			return french ? "Chaque niveau fait apparaître des Gorilles surpuissants et lourdement armés (jouer Gorille sans Sandbox vous tue)" : "Every level spawns with heavily armed overbuffed Gorillas (Playing as Gorilla without Sandbox kills you)";
		case "RandomChimpEvent2":
			return french ? "[RCE] Chimpanzés de mêlée aléatoires" : "[RCE] Random Melee Chimps";
		case "D_RandomChimpEvent2":
			return french ? "Les Gorilles portent désormais des armes de mêlée à la place (jouer Gorille sans Sandbox vous tue)" : "The Gorillas now carry melee weapons instead (Playing as Gorilla without Sandbox kills you)";
		default:
			return null;
		}
	}

	private static bool HasChimpMutator(GameController gc)
	{
		return gc != null && gc.challenges != null && (gc.challenges.Contains("RandomChimpEvent") || gc.challenges.Contains("RandomChimpEvent2"));
	}

	public static void SpawnChimps(GameController gc)
	{
		if (gc == null || gc.serverPlayer == false || gc.spawnerMain == null || gc.tileInfo == null || !HasChimpMutator(gc))
		{
			return;
		}
		if (gc.levelType == "HomeBase" || gc.levelType == "Tutorial" || gc.levelType == "Attract")
		{
			return;
		}
		int amount;
		System.Random random = new System.Random();
		if (gc.challenges.Contains("RandomChimpEvent"))
		{
			amount = random.Next(14, 19);
		}
		else
		{
			amount = random.Next(18, 23);
		}
		int spawned = 0;
		int attempts = 0;
		int maxAttempts = amount * 25;
		while (spawned < amount && attempts < maxAttempts)
		{
			attempts++;
			Vector2 location = gc.tileInfo.FindRandLocationGeneral(0.32f);
			if (location == Vector2.zero)
			{
				continue;
			}
			if (gc.playerAgent != null && Vector2.Distance(location, gc.playerAgent.tr.position) <= 12f)
			{
				continue;
			}
			Agent gorilla = gc.spawnerMain.SpawnAgent(new Vector3(location.x, location.y, 0f), null, "Gorilla");
			if (gorilla != null)
			{
				spawned++;
			}
		}
	}

	public static void OnAgentSetupStats(Agent agent)
	{
		if (agent == null || agent.gc == null || agent.agentName != "Gorilla" || !HasChimpMutator(agent.gc))
		{
			return;
		}
		GameController gc = agent.gc;
		agent.SetSpeed(3);
		agent.SetEndurance(3);
		agent.SetStrength(4);
		agent.SetAccuracy(4);
		if (gc.challenges.Contains("RandomChimpEvent"))
		{
			agent.inventory.AddItemPlayerStart("MachineGun", 0);
			agent.inventory.AddItemPlayerStart("Revolver", 0);
			agent.inventory.AddItemPlayerStart("RocketLauncher", 0);
			agent.statusEffects.RemoveTrait("CantUseGuns");
		}
		else if (gc.challenges.Contains("RandomChimpEvent2"))
		{
			agent.inventory.AddItemPlayerStart("Axe", 0);
			agent.inventory.AddItemPlayerStart("Sword", 0);
			agent.inventory.AddItemPlayerStart("Sledgehammer", 0);
		}
		if (gc.levelType == "HomeBase" && !gc.challenges.Contains("Sandbox") && agent.isPlayer != 0)
		{
			agent.statusEffects.ChangeHealth(-200f);
		}
	}

	public static bool OnSetupRelationshipOriginal(Relationships relationships, Agent agent, Agent otherAgent, GameController gc)
	{
		if (relationships == null || agent == null || otherAgent == null || !HasChimpMutator(gc))
		{
			return false;
		}
		if (gc.levelType == "HomeBase" || agent.agentName != "Gorilla" || otherAgent.agentName == "Gorilla")
		{
			return false;
		}
		relationships.SetRelInitial(otherAgent, "Hateful");
		relationships.SetRelHate(otherAgent, 5);
		return true;
	}

	public static void ReplaceGorillaBodyStrings(List<string> agentBodyStrings, GameController gc)
	{
		if (agentBodyStrings == null || !HasChimpMutator(gc))
		{
			return;
		}
		for (int i = 0; i < agentBodyStrings.Count; i++)
		{
			agentBodyStrings[i] = agentBodyStrings[i].Replace("Gorilla", "Guard");
		}
	}

	public static void AddChimpWeaponLists()
	{
		GameObject scriptObject = GameObject.Find("ScriptObject");
		if (scriptObject == null)
		{
			return;
		}
		RandomSelection component = scriptObject.GetComponent<RandomSelection>();
		if (component == null || component.randomListTable.ContainsKey("ChimpRWeapon1"))
		{
			return;
		}
		RandomList rList = component.CreateRandomList("ChimpRWeapon1", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Pistol", 8);
		component.CreateRandomElement(rList, "Shotgun", 4);
		component.CreateRandomElement(rList, "MachineGun", 2);
		component.CreateRandomElement(rList, "Revolver", 0);
		component.CreateRandomElement(rList, "RocketLauncher", 0);
		rList = component.CreateRandomList("ChimpRWeapon2", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Pistol", 6);
		component.CreateRandomElement(rList, "Shotgun", 6);
		component.CreateRandomElement(rList, "MachineGun", 4);
		component.CreateRandomElement(rList, "Revolver", 4);
		component.CreateRandomElement(rList, "RocketLauncher", 2);
		rList = component.CreateRandomList("ChimpRWeapon3", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Pistol", 4);
		component.CreateRandomElement(rList, "Shotgun", 8);
		component.CreateRandomElement(rList, "MachineGun", 6);
		component.CreateRandomElement(rList, "Revolver", 4);
		component.CreateRandomElement(rList, "RocketLauncher", 2);
		rList = component.CreateRandomList("ChimpRWeapon4", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Pistol", 0);
		component.CreateRandomElement(rList, "Shotgun", 6);
		component.CreateRandomElement(rList, "MachineGun", 8);
		component.CreateRandomElement(rList, "Revolver", 6);
		component.CreateRandomElement(rList, "RocketLauncher", 2);
		rList = component.CreateRandomList("ChimpRWeapon5", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Pistol", 0);
		component.CreateRandomElement(rList, "Shotgun", 4);
		component.CreateRandomElement(rList, "MachineGun", 8);
		component.CreateRandomElement(rList, "Revolver", 8);
		component.CreateRandomElement(rList, "RocketLauncher", 4);
		rList = component.CreateRandomList("ChimpMWeapon1", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Knife", 4);
		component.CreateRandomElement(rList, "BaseballBat", 4);
		component.CreateRandomElement(rList, "PoliceBaton", 4);
		component.CreateRandomElement(rList, "Axe", 2);
		component.CreateRandomElement(rList, "Sword", 2);
		component.CreateRandomElement(rList, "Sledgehammer", 0);
		rList = component.CreateRandomList("ChimpMWeapon2", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Knife", 6);
		component.CreateRandomElement(rList, "BaseballBat", 6);
		component.CreateRandomElement(rList, "PoliceBaton", 6);
		component.CreateRandomElement(rList, "Axe", 4);
		component.CreateRandomElement(rList, "Sword", 4);
		component.CreateRandomElement(rList, "Sledgehammer", 2);
		rList = component.CreateRandomList("ChimpMWeapon3", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Knife", 4);
		component.CreateRandomElement(rList, "BaseballBat", 8);
		component.CreateRandomElement(rList, "PoliceBaton", 8);
		component.CreateRandomElement(rList, "Axe", 6);
		component.CreateRandomElement(rList, "Sword", 6);
		component.CreateRandomElement(rList, "Sledgehammer", 2);
		rList = component.CreateRandomList("ChimpMWeapon4", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Knife", 0);
		component.CreateRandomElement(rList, "BaseballBat", 6);
		component.CreateRandomElement(rList, "PoliceBaton", 6);
		component.CreateRandomElement(rList, "Axe", 8);
		component.CreateRandomElement(rList, "Sword", 8);
		component.CreateRandomElement(rList, "Sledgehammer", 2);
		rList = component.CreateRandomList("ChimpMWeapon5", "AgentWeapons", "");
		component.CreateRandomElement(rList, "Knife", 0);
		component.CreateRandomElement(rList, "BaseballBat", 4);
		component.CreateRandomElement(rList, "PoliceBaton", 4);
		component.CreateRandomElement(rList, "Axe", 8);
		component.CreateRandomElement(rList, "Sword", 8);
		component.CreateRandomElement(rList, "Sledgehammer", 4);
	}

	public static void AddChimpWeapon(InvDatabase inventory, GameController gc)
	{
		if (inventory == null || inventory.agent == null || !HasChimpMutator(gc) || inventory.agent.agentName != "Gorilla")
		{
			return;
		}
		int difficulty = gc.FindScenarioDifficulty(inventory.agent);
		string text = "Empty";
		if (gc.challenges.Contains("RandomChimpEvent"))
		{
			text = inventory.rnd.RandomSelect("ChimpRWeapon" + difficulty, "AgentWeapons");
		}
		else if (gc.challenges.Contains("RandomChimpEvent2"))
		{
			text = inventory.rnd.RandomSelect("ChimpMWeapon" + difficulty, "AgentWeapons");
		}
		text = inventory.SwapWeaponTypes(text);
		if (text == "Empty" || text == "")
		{
			return;
		}
		InvItem invItem = inventory.AddItem(text, 1);
		int count;
		if (invItem.itemType == "WeaponMelee")
		{
			count = !gc.challenges.Contains("InfiniteMeleeDurability") ? int.Parse(inventory.rnd.RandomSelect("AgentMeleeDurability", "Others")) : 100;
		}
		else if (invItem.itemType == "WeaponProjectile")
		{
			float num = (float)int.Parse(inventory.rnd.RandomSelect("AgentProjectileBullets", "Others")) / 10f;
			count = gc.challenges.Contains("InfiniteAmmo") ? invItem.initCount : ((!gc.challenges.Contains("InfiniteAmmoNormalWeapons") || invItem.Categories.Contains("NonStandardWeapons") || invItem.Categories.Contains("NonStandardWeapons2")) ? ((int)((float)invItem.initCountAI * num)) : invItem.initCount);
		}
		else
		{
			count = invItem.initCount;
		}
		invItem.invItemCount = count;
	}
}
