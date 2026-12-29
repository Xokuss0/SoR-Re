using System.Collections.Generic;
using UnityEngine;

// In-game integration of the FollowerPlus follower inventory management feature
// (cf27n/FollowerPlus v0.1.0), adapted to the game's v99 code without BepInEx
// or RogueLibs.
public static class FollowerInventoryManagement
{
	// A loan is tied to the exact InvItem held by the follower and to the
	// lender's player identity. SessionData keeps the same InvItem instances
	// between levels (Store/RetrieveInventory3), so loans stay valid after a
	// level change even though the follower Agent is respawned.
	private class OwnedItem
	{
		public InvItem item;

		public int lenderIsPlayer;

		public int lenderPlayerColor;

		public OwnedItem(InvItem item, Agent lender)
		{
			this.item = item;
			lenderIsPlayer = lender.isPlayer;
			lenderPlayerColor = lender.playerColor;
		}

		public bool IsLentBy(Agent lender)
		{
			return lenderIsPlayer == lender.isPlayer && lenderPlayerColor == lender.playerColor;
		}
	}

	private static readonly List<OwnedItem> leasedItems = new List<OwnedItem>();

	private static readonly Dictionary<Agent, Agent> managedFollowers = new Dictionary<Agent, Agent>();

	public static void Reset()
	{
		// Called when a level is loaded: clear UI state only, because the
		// follower inventories (and their InvItem instances) carry over.
		managedFollowers.Clear();
	}

	public static void ResetLeases()
	{
		// Called on game restart / return to main menu: no loan or open
		// follower inventory from the previous run can remain.
		Reset();
		leasedItems.Clear();
	}

	public static string GetInterfaceName(string language)
	{
		switch (language)
		{
		case "spanish":
			return "Mostrar inventario";
		case "schinese":
			return "显示库存";
		case "german":
			return "Inventar anzeigen";
		case "brazilian":
			return "Exibir inventário";
		case "french":
			return "Afficher l'inventaire";
		case "russian":
			return "Инвентарь";
		case "koreana":
			return "인벤토리 표시";
		default:
			return "Show Inventory";
		}
	}

	public static void SetManagedFollower(Agent viewer, Agent follower)
	{
		if (viewer == null)
		{
			return;
		}
		if (follower == null)
		{
			managedFollowers.Remove(viewer);
		}
		else
		{
			managedFollowers[viewer] = follower;
		}
	}

	private static Agent GetManagedFollower(Agent viewer, InvDatabase chestDatabase)
	{
		if (viewer == null || chestDatabase == null)
		{
			return null;
		}
		if (viewer.worldSpaceGUI == null || !viewer.worldSpaceGUI.openedNPCChest)
		{
			return null;
		}
		Agent follower;
		if (!managedFollowers.TryGetValue(viewer, out follower) || follower == null)
		{
			return null;
		}
		if (chestDatabase != follower.inventory)
		{
			return null;
		}
		if (follower.employer != viewer && follower.mindControlAgent != viewer)
		{
			return null;
		}
		return follower;
	}

	public static bool IsManagingInventory(Agent agent, InvDatabase chestDatabase)
	{
		return GetManagedFollower(agent, chestDatabase) != null;
	}

	private static bool IsLeased(InvItem item)
	{
		for (int i = 0; i < leasedItems.Count; i++)
		{
			if (leasedItems[i].item == item)
			{
				return true;
			}
		}
		return false;
	}

	private static InvItem FindUnleasedItem(Agent borrower, string itemName)
	{
		for (int i = 0; i < borrower.inventory.InvItemList.Count; i++)
		{
			InvItem item = borrower.inventory.InvItemList[i];
			if (item != null && item.invItemName == itemName && !IsLeased(item))
			{
				return item;
			}
		}
		return null;
	}

	public static void AddBorrowedItem(string itemName, Agent lender, Agent borrower)
	{
		if (string.IsNullOrEmpty(itemName) || lender == null || borrower == null || borrower.inventory == null || borrower.inventory.InvItemList == null)
		{
			return;
		}
		InvItem borrowedItem = FindUnleasedItem(borrower, itemName);
		if (borrowedItem != null)
		{
			leasedItems.Add(new OwnedItem(borrowedItem, lender));
		}
	}

	private static void RemoveBorrowedItem(InvItem item, Agent lender)
	{
		for (int i = 0; i < leasedItems.Count; i++)
		{
			if (leasedItems[i].item == item && leasedItems[i].IsLentBy(lender))
			{
				leasedItems.RemoveAt(i);
				return;
			}
		}
	}

	private static bool IsBorrowedItem(InvItem item, Agent lender)
	{
		for (int i = 0; i < leasedItems.Count; i++)
		{
			if (leasedItems[i].item == item && leasedItems[i].IsLentBy(lender))
			{
				return true;
			}
		}
		return false;
	}

	private static bool TryGetFollowerItem(InvSlot slot, out InvItem item)
	{
		item = null;
		if (slot == null || slot.agent == null || slot.invInterface == null || slot.invInterface.chestDatabase == null)
		{
			return false;
		}
		InvDatabase chest = slot.invInterface.chestDatabase;
		if (GetManagedFollower(slot.agent, chest) == null)
		{
			return false;
		}
		if (chest.InvItemList == null || slot.slotNumber < 0 || slot.slotNumber >= chest.InvItemList.Count)
		{
			return false;
		}
		item = chest.InvItemList[slot.slotNumber];
		return item != null && item.invItemName != null;
	}

	public static bool IsBorrowedFollowerItem(InvSlot slot)
	{
		InvItem item;
		return TryGetFollowerItem(slot, out item) && IsBorrowedItem(item, slot.agent);
	}

	public static void UpdateFollowerInventoryVisuals(InvSlot slot)
	{
		if (slot == null || slot.slotType != "NPCChest")
		{
			return;
		}
		InvItem item;
		if (!TryGetFollowerItem(slot, out item))
		{
			return;
		}
		if (!IsBorrowedItem(item, slot.agent))
		{
			slot.myImage.color = new Color32(slot.br, 0, slot.br, slot.standardAlpha);
			slot.itemImage.color = new Color32(byte.MaxValue, byte.MaxValue, byte.MaxValue, slot.fadedItemAlpha);
		}
		slot.toolbarNumText.enabled = false;
	}

	public static bool TakeBackBorrowedItem(InvSlot slot)
	{
		InvItem item;
		if (!TryGetFollowerItem(slot, out item) || !IsBorrowedItem(item, slot.agent))
		{
			return false;
		}
		if (!slot.MoveFromChestToInventory())
		{
			return false;
		}
		RemoveBorrowedItem(item, slot.agent);
		return true;
	}
}
