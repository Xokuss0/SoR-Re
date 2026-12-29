// In-game integration of the Cruelty of Rogue v1.1.0 mutators
// (xSikorz/GameBanana 54658), adapted to the game's v99 code without BepInEx
// or RogueLibs.
public static class CrueltyOfRogue
{
	private static readonly System.Random vendingMachineRandom = new System.Random();

	public static string GetName(string name, string language)
	{
		bool french = language == "french";
		switch (name)
		{
		case "InstaDeath":
			return french ? "[COR] Mort instantanée" : "[COR] Insta-Death";
		case "D_InstaDeath":
			return french ? "Vous mourez quasiment en un seul coup, que demander de plus." : "You pretty much die in one hit, what much could you ask for.";
		case "KillerRollerSkates":
			return french ? "[COR] Rollers tueurs" : "[COR] Killer Roller Skates";
		case "D_KillerRollerSkates":
			return french ? "Donne de super nouveaux patins au robot qui vous poursuit, mieux vaut courir." : "Gives the robotic menace chase some sweet new kicks, better run.";
		case "RocketTurret":
			return french ? "[COR] Tourelles à roquettes" : "[COR] Rocket Turrets";
		case "D_RocketTurret":
			return french ? "Chaque tourelle tire des roquettes, comment ont-ils fait pour les faire tenir dedans ?" : "Every turret fires rockets, how did they fit these in?";
		case "VMMalfunction":
			return french ? "[COR] Distributeurs défectueux" : "[COR] Vending Machines Malfunction";
		case "D_VMMalfunction":
			return french ? "Certaines personnes ont signalé que les nouveaux distributeurs SamuelSung™ de remplacement explosaient spontanément au hasard lors de leur utilisation." : "Some people reported that the new replacement SamuelSung™ Vending Machines were randomly exploding spontaneously on usage.";
		case "LevelUpCurse":
			return french ? "[COR] Expérience indigne" : "[COR] Unworthy Experience";
		case "D_LevelUpCurse":
			return french ? "Les dieux des canailles vous jugent indigne de tous vos efforts, vous n'êtes plus béni par un soin complet." : "The rogue gods deem you unworthy for all of your efforts, you no longer get blessed with full health anymore.";
		case "SuperGoonLand":
			return french ? "[COR] Sécurité maximale" : "[COR] Maximum Security";
		case "D_SuperGoonLand":
			return french ? "De magnifiques nouvelles tenues, proposées avec leurs cours « Comment être un meilleur sbire » (Seulement 59,99 $ l'heure)." : "New magnificent suits, they were offered alongside their \"How-to-be-better-goons\" classes (Only 59.99$ an hour).";
		case "SpoiledExpired":
			return french ? "[COR] Avarié et périmé" : "[COR] Spoiled & Expired";
		case "D_SpoiledExpired":
			return french ? "Cette boîte de Fud indique « Exp. 10 AOÛT 2004 » au dos, qu'est-ce que ça peut faire de mal ?" : "This can of Fud says \"Exp. 10 AUG 2004\" on the back of it, how bad could that be?";
		case "IncreaseStatsLittle":
			return french ? "[COR] Touche-à-tout" : "[COR] Jack of All Trades";
		case "D_IncreaseStatsLittle":
			return french ? "Tout le monde semble plus fort, comme s'ils venaient tous de recevoir +1 dans toutes leurs statistiques, bizarre." : "Everyone seems to be stronger almost like they've just received +1 to all their stats or something, odd.";
		default:
			return null;
		}
	}

	public static void OnAgentSetupStats(Agent agent)
	{
		if (agent == null || agent.gc == null)
		{
			return;
		}
		if (agent.agentName == "Robot" && agent.gc.challenges.Contains("KillerRollerSkates"))
		{
			agent.statusEffects.AddTrait("RollerSkates");
		}
		if (agent.isPlayer == 0 && !agent.isDummy && agent.gc.challenges.Contains("IncreaseStatsLittle"))
		{
			float healthMaxBefore = agent.healthMax;
			agent.SetStrength(agent.strengthStatMod + 1);
			agent.SetEndurance(agent.enduranceStatMod + 1);
			agent.SetAccuracy(agent.accuracyStatMod + 1);
			agent.SetSpeed(agent.speedStatMod + 1);
			if (agent.agentName == "Robot")
			{
				agent.healthMax = healthMaxBefore;
			}
			agent.health = agent.healthMax;
		}
	}

	public static void OnVendingMachineInteract(ObjectReal machine)
	{
		if (machine == null || machine.gc == null || machine.gc.challenges == null)
		{
			return;
		}
		if (!machine.vendingMachine)
		{
			return;
		}
		if (!machine.gc.challenges.Contains("VMMalfunction"))
		{
			return;
		}
		if (vendingMachineRandom.Next(100) < 50)
		{
			machine.gc.spawnerMain.SpawnExplosion(machine, machine.tr.position, "Normal", false, -1, false, true);
		}
	}
}
