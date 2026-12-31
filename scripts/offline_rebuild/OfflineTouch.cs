using System;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Touch gameplay controls for Android (inactive on desktop). Pixel-art style:
/// - one pixelated analog movement stick on the left (moves and aims: attack follows the walk direction),
/// - four pixel face buttons A/B/X/Y on the right: A = Attack, B = Interact, X = Items, Y = Ability,
/// - a small MENU button top-right.
/// The player is forced to the gamepad controller path (controllerType "Gamepad", Xbox scheme), so the
/// game behaves like a gamepad player: walking sets the facing, guns use the movement direction
/// (Gun.FindWeaponAngleGamepad reads the stick axes from PlayerControl), and the UI shows gamepad labels.
/// Inputs are injected through the OfflineTouch patches: PlayerControl.keyCheck/keyCheckHeld and the
/// gamut pad branch of PlayerControl.Update use PressedButton/HeldButton, PlayerControl.Update calls
/// Apply for the axes and interact/inventory/menu edges. In the inventory only the X (Items) button
/// stays visible to close it; a single tap on an item slot uses/equips it (InvSlot patch).
/// </summary>
public class OfflineTouch : MonoBehaviour
{
	public static OfflineTouch instance;
	public static bool Enabled;
	// Kept for the old aim patches: AimActive is always false, facing follows movement.
	public static bool AimActive;
	public static float AimAngleDeg = 90f;

	private static float axisX;
	private static float axisY;
	private static bool heldAttack;
	private static bool heldInteract;
	private static bool heldAbility;
	private static bool pressAttack;
	private static bool pressInteract;
	private static bool pressAbility;
	private static bool pressItems;
	private static bool pressMenu;
	private static bool releaseInteract;
	private static int pressAttackFrame = -10;
	private static int pressInteractFrame = -10;
	private static int pressAbilityFrame = -10;
	private const float AttackRepeatDelay = 0.16f;
	private static float nextAttackRepeat;

	private bool inventoryMode;
	private bool gameplayNow;
	private int joyFinger = -1;
	private int attackFinger = -1;
	private int interactFinger = -1;
	private int itemsFinger = -1;
	private int abilityFinger = -1;
	private int menuFinger = -1;
	private Vector2 joyBase;
	private Vector2 joyKnob;

	private Canvas canvas;
	private Image joyBaseImg;
	private Image joyKnobImg;
	private ButtonUi btnA;
	private ButtonUi btnB;
	private ButtonUi btnX;
	private ButtonUi btnY;
	private ButtonUi btnMenu;

	private Sprite sprJoyBase;
	private Sprite sprJoyKnob;
	private Sprite sprA;
	private Sprite sprB;
	private Sprite sprX;
	private Sprite sprY;
	private Sprite sprMenu;

	private struct Controls
	{
		public float w;
		public float h;
		public float s;
		public float rJoy;
		public float rBtn;
		public float rMenu;
		public Vector2 joyRest;
		public Vector2 a;
		public Vector2 b;
		public Vector2 x;
		public Vector2 y;
		public Vector2 menu;
	}

	private Controls layout;

	private class ButtonUi
	{
		public Image img;
		public Vector2 pos;
		public float radius;
		public bool shown;
		public bool pressed;
	}

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
	private static void Boot()
	{
		try
		{
			bool mobile = Application.isMobilePlatform || Application.platform == RuntimePlatform.Android;
			bool forced = Environment.GetEnvironmentVariable("SOR_TOUCH") == "1";
			if ((!mobile && !forced) || instance != null)
			{
				return;
			}
			Enabled = true;
			AimActive = false;
			GameObject go = new GameObject("OfflineTouch");
			UnityEngine.Object.DontDestroyOnLoad(go);
			instance = go.AddComponent<OfflineTouch>();
			instance.CreateUi();
		}
		catch (Exception e)
		{
			UnityEngine.Debug.LogWarning("[OfflineTouch] boot failed: " + e.Message);
		}
	}

	public static bool TouchPlayer(Agent myAgent)
	{
		return Enabled && myAgent != null && myAgent.isPlayer == 1;
	}

	public static bool PressedButton(string text)
	{
		if (!Enabled)
		{
			return false;
		}
		int f = Time.frameCount;
		bool attack = text == "AttackK" || text == "AttackJ";
		bool interact = text == "InteractK" || text == "InteractJ";
		bool ability = text == "SpecialAbilityK" || text == "SpecialAbilityJ";
		if (attack && pressAttack && f - pressAttackFrame <= 2)
		{
			pressAttack = false;
			return true;
		}
		if (interact && pressInteract && f - pressInteractFrame <= 2)
		{
			pressInteract = false;
			return true;
		}
		if (ability && pressAbility && f - pressAbilityFrame <= 2)
		{
			pressAbility = false;
			return true;
		}
		return false;
	}

	public static bool HeldButton(string text)
	{
		if (!Enabled)
		{
			return false;
		}
		if (text == "AttackK" || text == "AttackJ")
		{
			return heldAttack;
		}
		if (text == "InteractK" || text == "InteractJ")
		{
			return heldInteract;
		}
		if (text == "SpecialAbilityK" || text == "SpecialAbilityJ")
		{
			return heldAbility;
		}
		return false;
	}

	public static void Apply(PlayerControl pc, int i)
	{
		if (!Enabled || pc == null || i != 0)
		{
			return;
		}
		pc.heldAxisX[0] = axisX;
		pc.heldAxisY[0] = axisY;
		if (pressInteract)
		{
			pc.pressedInteract[0] = true;
		}
		if (heldInteract)
		{
			pc.heldInteract[0] = true;
		}
		if (releaseInteract)
		{
			pc.releasedInteract[0] = true;
			releaseInteract = false;
		}
		if (pressItems)
		{
			pc.pressedInventory[0] = true;
			pressItems = false;
		}
		if (pressMenu)
		{
			pc.pressedMenu[0] = true;
			pressMenu = false;
		}
	}

	private static bool BasicState(GameController gc, out Agent agent)
	{
		agent = null;
		try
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
			if (a == null || a.dead || a.mainGUI == null)
			{
				return false;
			}
			agent = a;
			return true;
		}
		catch
		{
			return false;
		}
	}

	private static bool IsGameplay(GameController gc, out bool inventoryOpen)
	{
		inventoryOpen = false;
		Agent a;
		if (!BasicState(gc, out a))
		{
			return false;
		}
		if (a.mainGUI.openedInventory)
		{
			inventoryOpen = true;
			return false;
		}
		if (a.mainGUI.openedCharacterSheet || a.mainGUI.openedQuestSheet || a.mainGUI.openedBigImage || a.mainGUI.showingInterface)
		{
			return false;
		}
		if (a.worldSpaceGUI != null && (a.worldSpaceGUI.openedObjectButtons || a.worldSpaceGUI.openedUseOn))
		{
			return false;
		}
		return true;
	}

	private static void ForceGamepad(GameController gc)
	{
		try
		{
			if (gc == null || gc.mainGUI == null || gc.mainGUI.menuGUI == null)
			{
				return;
			}
			if (!gc.loadCompleteReally || gc.mainGUI.menuGUI.titleScreen || gc.mainGUI.menuGUI.onMenu || gc.mainGUI.openedCharacterSelect || gc.mainGUI.openedCharacterCreation)
			{
				return;
			}
			if (gc.sessionDataBig != null && gc.sessionDataBig.player1Controller != "Gamepad")
			{
				gc.sessionDataBig.player1Controller = "Gamepad";
			}
			Agent p = gc.playerAgent;
			if (p == null && gc.playerControl != null && gc.playerControl.player != null && gc.playerControl.player.Length > 0)
			{
				p = gc.playerControl.player[0];
			}
			if (p != null)
			{
				if (p.controllerType != "Gamepad")
				{
					p.controllerType = "Gamepad";
				}
				if (p.controllerTypeSpecific != "Xbox")
				{
					p.controllerTypeSpecific = "Xbox";
				}
			}
			if (gc.playerControl != null)
			{
				if (gc.playerControl.player != null && gc.playerControl.player.Length > 0 && gc.playerControl.player[0] != null && gc.playerControl.player[0].controllerType != "Gamepad")
				{
					gc.playerControl.player[0].controllerType = "Gamepad";
				}
				if (gc.playerControl.controller1 != "Xbox")
				{
					gc.playerControl.controller1 = "Xbox";
				}
				if (gc.playerControl.keyboardPlayer != null)
				{
					gc.playerControl.keyboardPlayer = null;
				}
			}
		}
		catch
		{
		}
	}

	private static Controls BuildLayout()
	{
		Controls c = new Controls();
		c.w = Screen.width;
		c.h = Screen.height;
		c.s = Mathf.Min(c.w, c.h);
		float s = c.s;
		c.rJoy = 0.125f * s;
		c.rBtn = 0.078f * s;
		c.rMenu = 0.052f * s;
		// Bottom-left origin (same coordinates as Touch.position and uGUI anchors).
		c.joyRest = new Vector2(c.rJoy + 0.095f * s, c.rJoy + 0.10f * s);
		float cx = c.w - 0.27f * s;
		float cy = 0.215f * s;
		float gap = c.rBtn * 1.02f;
		c.a = new Vector2(cx, cy - gap);
		c.y = new Vector2(cx, cy + gap);
		c.x = new Vector2(cx - gap, cy);
		c.b = new Vector2(cx + gap, cy);
		c.menu = new Vector2(c.w - 0.105f * s, c.h - 0.085f * s);
		return c;
	}

	private void ResetInput()
	{
		joyFinger = -1;
		attackFinger = -1;
		interactFinger = -1;
		itemsFinger = -1;
		abilityFinger = -1;
		menuFinger = -1;
		axisX = 0f;
		axisY = 0f;
		heldAttack = false;
		heldInteract = false;
		heldAbility = false;
		pressAttack = false;
		pressInteract = false;
		pressAbility = false;
		pressItems = false;
		pressMenu = false;
		releaseInteract = false;
	}

	// ----- uGUI creation -----

	private static Sprite MakeSprite(string b64)
	{
		Texture2D tex = new Texture2D(2, 2, TextureFormat.RGBA32, false);
		tex.LoadImage(Convert.FromBase64String(b64));
		tex.wrapMode = TextureWrapMode.Clamp;
		tex.filterMode = FilterMode.Point;
		tex.Apply(false, false);
		return Sprite.Create(tex, new Rect(0f, 0f, tex.width, tex.height), new Vector2(0.5f, 0.5f), 100f);
	}

	private static Image MakeImage(string name, Sprite sprite, Transform parent)
	{
		GameObject go = new GameObject(name, typeof(RectTransform));
		go.transform.SetParent(parent, false);
		Image img = go.AddComponent<Image>();
		img.sprite = sprite;
		img.type = Image.Type.Simple;
		img.raycastTarget = false;
		img.color = Color.white;
		RectTransform rt = go.GetComponent<RectTransform>();
		rt.anchorMin = new Vector2(0f, 0f);
		rt.anchorMax = new Vector2(0f, 0f);
		rt.pivot = new Vector2(0.5f, 0.5f);
		rt.anchoredPosition = Vector2.zero;
		rt.sizeDelta = new Vector2(10f, 10f);
		return img;
	}

	private ButtonUi MakeButton(string name, Sprite sprite)
	{
		ButtonUi b = new ButtonUi();
		b.img = MakeImage(name, sprite, canvas.transform);
		return b;
	}

	private void CreateUi()
	{
		GameObject canvasGo = new GameObject("OfflineTouchCanvas");
		UnityEngine.Object.DontDestroyOnLoad(canvasGo);
		canvas = canvasGo.AddComponent<Canvas>();
		canvas.renderMode = RenderMode.ScreenSpaceOverlay;
		canvas.sortingOrder = 50;
		CanvasScaler scaler = canvasGo.AddComponent<CanvasScaler>();
		scaler.uiScaleMode = CanvasScaler.ScaleMode.ConstantPixelSize;
		scaler.scaleFactor = 1f;
		sprJoyBase = MakeSprite(JOY_BASE);
		sprJoyKnob = MakeSprite(JOY_KNOB);
		sprA = MakeSprite(BTN_A);
		sprB = MakeSprite(BTN_B);
		sprX = MakeSprite(BTN_X);
		sprY = MakeSprite(BTN_Y);
		sprMenu = MakeSprite(BTN_MENU);
		joyBaseImg = MakeImage("JoyBase", sprJoyBase, canvasGo.transform);
		joyKnobImg = MakeImage("JoyKnob", sprJoyKnob, canvasGo.transform);
		btnA = MakeButton("ButtonA", sprA);
		btnB = MakeButton("ButtonB", sprB);
		btnX = MakeButton("ButtonX", sprX);
		btnY = MakeButton("ButtonY", sprY);
		btnMenu = MakeButton("ButtonMenu", sprMenu);
		canvas.enabled = false;
	}

	private static void SetRect(Image img, Vector2 pos, float width, float height)
	{
		RectTransform rt = img.rectTransform;
		rt.anchoredPosition = pos;
		rt.sizeDelta = new Vector2(width, height);
	}

	private static void SetVisible(Image img, bool visible)
	{
		if (img != null && img.gameObject.activeSelf != visible)
		{
			img.gameObject.SetActive(visible);
		}
	}

	private static bool InCircle(Vector2 p, Vector2 center, float radius)
	{
		float dx = p.x - center.x;
		float dy = p.y - center.y;
		return dx * dx + dy * dy <= radius * radius;
	}

	private void ShowButton(ButtonUi b, Vector2 pos, float radius, bool visible, bool pressed, bool menuPlate)
	{
		SetVisible(b.img, visible);
		if (!visible)
		{
			b.shown = false;
			return;
		}
		b.shown = true;
		b.pos = pos;
		b.radius = radius;
		bool changed = b.pressed != pressed;
		b.pressed = pressed;
		if (changed)
		{
			b.img.color = pressed ? new Color(0.78f, 0.78f, 0.78f, 1f) : Color.white;
		}
		if (menuPlate)
		{
			SetRect(b.img, pos, radius * 3.4f, radius * 1.25f);
		}
		else
		{
			float d = radius * (pressed ? 2.15f : 2.3f);
			SetRect(b.img, pos, d, d);
		}
	}

	// ----- Unity callbacks -----

	private void Update()
	{
		if (!Enabled)
		{
			return;
		}
		GameController gc = GameController.gameController;
		if (gc != null && gc.sessionDataBig != null && !gc.sessionDataBig.trackpadMode)
		{
			gc.sessionDataBig.trackpadMode = true;
		}
		ForceGamepad(gc);
		bool inventoryOpen = false;
		bool gameplay = IsGameplay(gc, out inventoryOpen);
		bool active = gameplay || inventoryOpen;
		inventoryMode = inventoryOpen;
		gameplayNow = gameplay;
		if (canvas != null && canvas.enabled != active)
		{
			canvas.enabled = active;
		}
		if (Input.simulateMouseWithTouches == gameplay)
		{
			// In gameplay a touch must not fire mouse-based actions; in menus and in the
			// inventory mouse emulation stays on so taps keep working on the game UI.
			Input.simulateMouseWithTouches = !gameplay;
		}
		if (!active)
		{
			ResetInput();
			return;
		}
		int f = Time.frameCount;
		if (pressAttack && f - pressAttackFrame > 2)
		{
			pressAttack = false;
		}
		if (pressInteract && f - pressInteractFrame > 2)
		{
			pressInteract = false;
		}
		if (pressAbility && f - pressAbilityFrame > 2)
		{
			pressAbility = false;
		}
		if (inventoryOpen)
		{
			// Only the X (Items) button stays alive to close the inventory.
			joyFinger = -1;
			attackFinger = -1;
			interactFinger = -1;
			abilityFinger = -1;
			menuFinger = -1;
			axisX = 0f;
			axisY = 0f;
			heldAttack = false;
			heldInteract = false;
			heldAbility = false;
			releaseInteract = false;
		}
		Controls l = layout;
		if (l.s <= 0f || l.w != Screen.width || l.h != Screen.height)
		{
			l = BuildLayout();
			layout = l;
		}
		int count = Input.touchCount;
		for (int idx = 0; idx < count; idx++)
		{
			Touch t = Input.GetTouch(idx);
			Vector2 p = t.position;
			if (t.phase == TouchPhase.Began)
			{
				if (itemsFinger == -1 && InCircle(p, l.x, l.rBtn * 1.25f))
				{
					itemsFinger = t.fingerId;
					pressItems = true;
				}
				else if (gameplay)
				{
					if (menuFinger == -1 && InCircle(p, l.menu, l.rMenu * 1.5f))
					{
						menuFinger = t.fingerId;
						pressMenu = true;
					}
					else if (abilityFinger == -1 && InCircle(p, l.y, l.rBtn * 1.25f))
					{
						abilityFinger = t.fingerId;
						pressAbility = true;
						pressAbilityFrame = f;
						heldAbility = true;
					}
					else if (interactFinger == -1 && InCircle(p, l.b, l.rBtn * 1.25f))
					{
						interactFinger = t.fingerId;
						pressInteract = true;
						pressInteractFrame = f;
						heldInteract = true;
					}
					else if (attackFinger == -1 && InCircle(p, l.a, l.rBtn * 1.25f))
					{
						attackFinger = t.fingerId;
						pressAttack = true;
						pressAttackFrame = f;
						heldAttack = true;
						nextAttackRepeat = Time.unscaledTime + AttackRepeatDelay;
					}
					else if (joyFinger == -1 && p.x < 0.48f * l.w)
					{
						joyFinger = t.fingerId;
						joyBase = p;
						joyKnob = p;
					}
				}
			}
			if (inventoryOpen)
			{
				if (t.fingerId == itemsFinger && (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled))
				{
					itemsFinger = -1;
				}
				continue;
			}
			if (t.fingerId == joyFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled)
				{
					joyFinger = -1;
					axisX = 0f;
					axisY = 0f;
				}
				else
				{
					Vector2 d = p - joyBase;
					float len = d.magnitude;
					if (len > l.rJoy)
					{
						d = d / len * l.rJoy;
						len = l.rJoy;
					}
					joyKnob = joyBase + d;
					float m = len / l.rJoy;
					float dz = 0.12f;
					float outm = m <= dz ? 0f : (m - dz) / (1f - dz);
					if (len > 0.0001f)
					{
						// Touch.position is bottom-left; world +y is up: no Y flip.
						axisX = d.x / len * outm;
						axisY = d.y / len * outm;
					}
					else
					{
						axisX = 0f;
						axisY = 0f;
					}
				}
			}
			else if (t.fingerId == attackFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.a).magnitude > l.rBtn * 2.4f)
				{
					attackFinger = -1;
					heldAttack = false;
				}
			}
			else if (t.fingerId == interactFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.b).magnitude > l.rBtn * 2.4f)
				{
					interactFinger = -1;
					heldInteract = false;
					releaseInteract = true;
				}
			}
			else if (t.fingerId == abilityFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.y).magnitude > l.rBtn * 2.4f)
				{
					abilityFinger = -1;
					heldAbility = false;
				}
			}
			else if (t.fingerId == menuFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled)
				{
					menuFinger = -1;
				}
			}
		}
		if (itemsFinger != -1)
		{
			for (int idx = 0; idx < count; idx++)
			{
				Touch t = Input.GetTouch(idx);
				if (t.fingerId == itemsFinger && (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled))
				{
					itemsFinger = -1;
				}
			}
		}
		if (gameplay && heldAttack && attackFinger != -1 && Time.unscaledTime >= nextAttackRepeat)
		{
			nextAttackRepeat = Time.unscaledTime + AttackRepeatDelay;
			pressAttack = true;
			pressAttackFrame = f;
		}
	}

	private void UpdateVisuals(Controls l)
	{
		if (l.s <= 0f)
		{
			return;
		}
		if (inventoryMode)
		{
			ShowButton(btnX, l.x, l.rBtn, true, itemsFinger != -1, false);
			ShowButton(btnA, l.a, l.rBtn, false, false, false);
			ShowButton(btnB, l.b, l.rBtn, false, false, false);
			ShowButton(btnY, l.y, l.rBtn, false, false, false);
			ShowButton(btnMenu, l.menu, l.rMenu, false, false, true);
			SetVisible(joyBaseImg, false);
			SetVisible(joyKnobImg, false);
			return;
		}
		if (!gameplayNow)
		{
			return;
		}
		ShowButton(btnA, l.a, l.rBtn, true, attackFinger != -1, false);
		ShowButton(btnB, l.b, l.rBtn, true, interactFinger != -1, false);
		ShowButton(btnX, l.x, l.rBtn, true, itemsFinger != -1, false);
		ShowButton(btnY, l.y, l.rBtn, true, abilityFinger != -1, false);
		ShowButton(btnMenu, l.menu, l.rMenu, true, menuFinger != -1, true);
		bool joyActive = joyFinger != -1;
		Vector2 jBase = joyActive ? joyBase : l.joyRest;
		Vector2 jKnob = joyActive ? joyKnob : l.joyRest;
		SetVisible(joyBaseImg, true);
		SetVisible(joyKnobImg, true);
		joyBaseImg.color = joyActive ? new Color(1f, 1f, 1f, 0.96f) : new Color(1f, 1f, 1f, 0.62f);
		joyKnobImg.color = joyActive ? new Color(1f, 1f, 1f, 1f) : new Color(1f, 1f, 1f, 0.78f);
		SetRect(joyBaseImg, jBase, l.rJoy * 2.05f, l.rJoy * 2.05f);
		SetRect(joyKnobImg, jKnob, l.rJoy * 0.95f, l.rJoy * 0.95f);
	}

	private void LateUpdate()
	{
		if (!Enabled || canvas == null || !canvas.enabled)
		{
			return;
		}
		UpdateVisuals(layout);
	}

	private const string JOY_BASE = "iVBORw0KGgoAAAANSUhEUgAAADgAAAA4CAYAAACohjseAAABpklEQVR42u3asW0DMQwFUI9gIC4CVylSuHAdZAIPkTIDeIgMkt1SZ4gEZ+CAw5mSSIr85CUS8Esb9/AF2CdxtxtrrLt1POx/NPmTqPRYa1gaaO2hPj/eVUkDtYZxoZuHhUKRMA40De70dKym9fnr2+UWN6QG1kJxsTNuGVOkFKeFUVAKZ47k4qiHfDk/f0tCfQcX6dpeL2zO48P+awoX2dViFA6GlOK0MApXgpptVU57CBwXKW4xE66FvLyeb2EDUe1JcCXgjFsDq8iMOAq5xIla5ALRuDVSBfRurxfX3aJnexa47ha9gJY4N6B2e1rjWtsUCvTApQF64VIAPXHhQG9cKBCBCwOicCFAJM4NWPqhR+Og/2QicBDglGic+xvF5trbQovmL7yZkBKc6FyGuivIDlQfGy5Ps5BI0/ZKLVLnkQhkCydur9Ri6VR5fcTuAePiuu8nUEgIjkLWrrKoq69eWA2n3praFmtQTWows/Y0yPkBvGDmuNoQQgm3jgWKgkEmLVo4q4TOykxBwkInnjYP4w7jWcPSTh2OudH/Nv07hsHHul+/ldeSRwn0M9YAAAAASUVORK5CYII=";
	private const string JOY_KNOB = "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAtElEQVR42tXXsQ2AMAxEUUagoGIUpmIAJmICWrahZYIg2kh2Yt85BCS3vA+RIBmGv13zNCZtPkFDY/KbXueqDi3CClNDEFgLaY67Ith4HgHj6T7EgSJqXj2CF5ciGn9n3xZfAAsXA1rhYoQnwItTAhAcDkBxKICBuwNYuCuAiZsD2LjrWxCOIwEWvCrAEuHFi3/ECFx9emtEGF6zFAgO7wub4NK2HIGp54NmcDdHsy4Op5HXA5eVBWi9hwacAAAAAElFTkSuQmCC";
	private const string BTN_A = "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAYAAAAehFoBAAABQklEQVR42uXZzQ2CQBAFYErw4MkqqMMCLMNYhOVYjxVYhDcMJiQbsuzOe/P2ByWZG4Evw8AMu8Pwb8fpeJiQ2AWyGT518/vzlozqcAaJ4LuELnF5nL8hh6uhITYMCboWVoKujXWjW2Bj6O6xMJrFTu9XNoqgdwX2lIIFvFxbhkbBIcbSfplsm8BMVkuBQ7S7HNDHzZTHeB3jWe4RPGOzYPZFU4MX7BrdJXiNLQJGYwscw0rA64wpwFtYNzj2iL3gFNYFztWk9TscgnNYGmx5iVCwBUuBFd/VIuAYWtUIWDDU6ZSdSwqOlUWuz9cGJ8dLyxRVA2yeh9Xg+eZyMIpGZwMUDP/TMX8FyCAjATPorfMtEDfWk2nrIOOuW8tSVQuse32tayyDbo5NLWirsNVX4lls030Opmt1tZv0c3t2f7fz+gEvBj7/iv9a7gAAAABJRU5ErkJggg==";
	private const string BTN_B = "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAYAAAAehFoBAAABQUlEQVR42uXZvQ3CQAwFYEagoGIAKnagZxQmYACWYw9KBqALAinSKTIXv+d3PyFI7hB88l3si2+zWdtnv9sOSCwC2Qyf+/Pn9ZKN6nAGieC7hI5xP5++IYeroSk2DQm6FlaCro0No1tgLXT3WBiNYIfXA4oi6EWB0a2AgsfflqEjYM+5gcm2C+x9mGqAU3S4MqDLzWyP2/FgZ7lH8Ac7C0bqa0nwiJ2iuwRPsUXASB1Ol9iDlYCnGVOAf2HDYGuJo40jhw2B5/YkU4fnsDTY8xChYA+WAivqqvX9MNhCqxoBC4Y6nbJzScHWtpjr87XB2eOl5xSFljUrY3R2FwlG0WzjQCuD+52OeSvwhBTMoEuAQ7MJZq7gzaIEa42qWmDD87WusQy6OTY30FZhq0/iWWzTew6ma3V1m/R3d3aru3l9AzJxXd0dV3UoAAAAAElFTkSuQmCC";
	private const string BTN_X = "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAYAAAAehFoBAAABWUlEQVR42uXZwQ3CMAwF0I7AgRMTsAUrMAxiCsZgGfbgyADcWhWpKIqcxP7+TQKt5EuVKk+uk6bJMGztOux3oyV+AtkMn+v8cn9lozocQVrwXUKXOF0fn6DD2dAQGwYFXQtLQdfGutEtsBK6e6wZbcGO7+c3NNiwPQ3NBMcAOthaCiEgfk4CSO1daBY41flqYO1gsgIQcIh2zww1wMfzTc6yZyqbn0kNKOl+2FcJWwSjKy82eMHGaDe49LrRMlgFnBogjDKgg3MjmlUGNHDplbLKgALWIEvZtmJhsDarFrAGC4HRMsiVhxabBUtoa1aluo2zjWBVYKQMqoClsmDPBlJ7qBykLGtWUTXA6vUwGzx3Tgdb0Vrw0rkVbP6nQ/5wLQsZChhBp9prIG6sJ9PIF4yClbaqWmDd+2tdYxF0c2xuQ5uFrb4Tj2KbnnMgX62uTpP+7sxucyevE/fR0DyAdDIHAAAAAElFTkSuQmCC";
	private const string BTN_Y = "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAYAAAAehFoBAAABU0lEQVR42uXZMQ7CMAwF0B6BgYmJc3AyBg7DGTgLIyNXQGIrAqkoipzY/v5NCkXyglrlKXVS1xmGtf12283oiZ9AdsPXBn/cjtVoDkeQHvwioVNcL4dP0OFsaIpNg4JuhaWgW2PD6B5YCb14rBvtwY7P+zcs2PR6GpoJzgF0sDcVUkB+nwSQrg+hWeDS4LOBrYvJC0DAKTq8M7QAn097eZYjW9n7ntKCkv5Px9KwKhitvNjgCZujw2DtcaNpMAu4tEAYaUAH11Y0Kw1oYO2RstKAArbsm16whoXB1krLA7ZgIbCnNLSCrdgqWEJ7a1kLGMGawEjxrYE92CJYSgsEq4G9WDEdpFlGsTVwBNscjGBVMAvNAru/6SKznL+OZwMz0RFwqDeBYNGchbBSq6oHNtxfWzQWQXfH1hraLGzzTjzjDdb8nMO6dS32NOnvzuxWd/L6AixMrE4C3EgjAAAAAElFTkSuQmCC";
	private const string BTN_MENU = "iVBORw0KGgoAAAANSUhEUgAAADwAAAAWCAYAAACcy/8iAAAAwUlEQVR42u2X0Q2AIAxEHcEPv5zBAZzAQRzFQZzHcdwAownGNNQ7QY2RklwiFA4eH9gWRY6trkqXgww4S+Bx6He5edp0HDuL+z5Sqj87fxUN3LXNbrB+hyTjLLC2nvVn5icBIzC/VvaRNH+5j+aP5hswCyw3jD2QdkB0sQb8NjDqIxAWyIDfBvbG7IE0IWD2UTTgp4DvfrS0izDgrwJfTS1Zf/Z3FgV8TMZDsVA8tnhg/VGRIvNnCtjqYQP+AXBObQHblRjI1MVKWgAAAABJRU5ErkJggg==";
}
