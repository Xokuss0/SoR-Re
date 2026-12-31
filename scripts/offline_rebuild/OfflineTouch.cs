using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Touch gameplay controls for Android (inactive on desktop, so keyboard/mouse/gamepad
/// stay unchanged):
/// - a dynamic virtual joystick in the lower-left part of the screen (analog movement),
/// - three touch buttons in the lower-right: Attack, Interact and Items (inventory).
/// Drawn with a runtime uGUI Canvas (cheap, unlike IMGUI on mobile). The game reads them
/// through a few patches: PlayerControl.keyCheck/keyCheckHeld use PressedButton/HeldButton,
/// PlayerControl.Update calls Apply for the analog axes, the interact flags and the
/// inventory button, and Movement uses the analog branch when OfflineTouch.Enabled is true.
/// Trackpad mode is enabled on Android so attacks aim along the facing direction instead of
/// the (nonexistent) mouse cursor. While the inventory is open, only the Items button
/// stays visible so a touch-only player can close it.
/// </summary>
public class OfflineTouch : MonoBehaviour
{
	public static OfflineTouch instance;
	public static bool Enabled;

	private static float axisX;
	private static float axisY;
	private static bool heldAttack;
	private static bool heldInteract;
	private static bool heldItems;
	private static bool pressAttack;
	private static bool pressInteract;
	private static bool pressItems;
	private static bool releaseAttack;
	private static bool releaseInteract;
	private static int pressAttackFrame = -10;
	private static int pressInteractFrame = -10;
	private static int pressItemsFrame = -10;

	private bool inventoryMode;
	private int joyFinger = -1;
	private int attackFinger = -1;
	private int interactFinger = -1;
	private int itemsFinger = -1;
	private Vector2 joyBase;
	private Vector2 joyKnob;

	private Canvas canvas;
	private Image joyBaseImg;
	private Image joyKnobImg;
	private Image attackImg;
	private Image attackRing;
	private Image interactImg;
	private Image interactRing;
	private Image itemsImg;
	private Image itemsRing;
	private Text attackText;
	private Text interactText;
	private Text itemsText;
	private Sprite discSprite;
	private Sprite ringSprite;
	private int lastFontSize = -1;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
	private static void Boot()
	{
		try
		{
			bool mobile = Application.isMobilePlatform || Application.platform == RuntimePlatform.Android;
			bool forced = System.Environment.GetEnvironmentVariable("SOR_TOUCH") == "1";
			if ((!mobile && !forced) || instance != null)
			{
				return;
			}
			Enabled = true;
			GameObject go = new GameObject("OfflineTouch");
			UnityEngine.Object.DontDestroyOnLoad(go);
			instance = go.AddComponent<OfflineTouch>();
			instance.CreateUi();
		}
		catch (System.Exception e)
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
		if ((text == "AttackK" || text == "AttackJ") && pressAttack && f - pressAttackFrame <= 2)
		{
			pressAttack = false;
			return true;
		}
		if ((text == "InteractK" || text == "InteractJ") && pressInteract && f - pressInteractFrame <= 2)
		{
			pressInteract = false;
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
			// Only the Items button stays active so a touch-only player can close the inventory.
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

	private void ResetState()
	{
		joyFinger = -1;
		attackFinger = -1;
		interactFinger = -1;
		itemsFinger = -1;
		axisX = 0f;
		axisY = 0f;
		heldAttack = false;
		heldInteract = false;
		heldItems = false;
		pressAttack = false;
		pressInteract = false;
		pressItems = false;
		releaseAttack = false;
		releaseInteract = false;
	}

	private struct Layout
	{
		public float w;
		public float h;
		public float s;
		public float rJoy;
		public float rAttack;
		public float rInteract;
		public float rItems;
		public Vector2 attackCenter;
		public Vector2 interactCenter;
		public Vector2 itemsCenter;
	}

	private static Layout GetLayout()
	{
		Layout l = new Layout();
		l.w = Screen.width;
		l.h = Screen.height;
		l.s = Mathf.Min(l.w, l.h);
		l.rJoy = 0.17f * l.s;
		l.rAttack = 0.105f * l.s;
		l.rInteract = 0.082f * l.s;
		l.rItems = 0.070f * l.s;
		// GUI coordinates: origin top-left, y down.
		l.attackCenter = new Vector2(l.w - l.rAttack - 0.04f * l.s, l.h - l.rAttack - 0.05f * l.s);
		l.interactCenter = new Vector2(l.attackCenter.x - l.rAttack - l.rInteract - 0.02f * l.s, l.h - l.rInteract - 0.04f * l.s);
		l.itemsCenter = new Vector2(l.attackCenter.x - 0.005f * l.s, l.attackCenter.y - l.rAttack - l.rItems - 0.03f * l.s);
		return l;
	}

	// ----- uGUI drawing -----

	private static Sprite MakeCircleSprite(bool ring)
	{
		int size = 64;
		Texture2D tex = new Texture2D(size, size, TextureFormat.RGBA32, false);
		tex.wrapMode = TextureWrapMode.Clamp;
		tex.filterMode = FilterMode.Bilinear;
		for (int y = 0; y < size; y++)
		{
			for (int x = 0; x < size; x++)
			{
				float dx = (x + 0.5f) / size * 2f - 1f;
				float dy = (y + 0.5f) / size * 2f - 1f;
				float d = Mathf.Sqrt(dx * dx + dy * dy);
				float fill = Mathf.Clamp01((0.96f - d) * 24f);
				float edge = fill * Mathf.Clamp01((d - 0.84f) * 24f);
				tex.SetPixel(x, y, new Color(1f, 1f, 1f, ring ? edge : fill));
			}
		}
		tex.Apply();
		return Sprite.Create(tex, new Rect(0f, 0f, size, size), new Vector2(0.5f, 0.5f), 100f);
	}

	private static Image MakeImage(string name, Sprite sprite, Color color, Transform parent)
	{
		GameObject go = new GameObject(name, typeof(RectTransform));
		go.transform.SetParent(parent, false);
		Image img = go.AddComponent<Image>();
		img.sprite = sprite;
		img.raycastTarget = false;
		img.color = color;
		RectTransform rt = go.GetComponent<RectTransform>();
		rt.anchorMin = new Vector2(0f, 0f);
		rt.anchorMax = new Vector2(0f, 0f);
		rt.pivot = new Vector2(0.5f, 0.5f);
		return img;
	}

	private static Text MakeText(string name, Transform parent)
	{
		GameObject go = new GameObject(name, typeof(RectTransform));
		go.transform.SetParent(parent, false);
		Text t = go.AddComponent<Text>();
		t.alignment = TextAnchor.MiddleCenter;
		t.fontStyle = FontStyle.Bold;
		t.horizontalOverflow = HorizontalWrapMode.Overflow;
		t.verticalOverflow = VerticalWrapMode.Overflow;
		t.raycastTarget = false;
		t.color = Color.white;
		Font f = null;
		try
		{
			f = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		}
		catch
		{
		}
		if (f == null)
		{
			try
			{
				f = Resources.GetBuiltinResource<Font>("Arial.ttf");
			}
			catch
			{
			}
		}
		if (f != null)
		{
			t.font = f;
		}
		Shadow sh = go.AddComponent<Shadow>();
		sh.effectColor = new Color(0f, 0f, 0f, 0.85f);
		sh.effectDistance = new Vector2(1f, -2f);
		RectTransform rt = go.GetComponent<RectTransform>();
		rt.anchorMin = new Vector2(0f, 0f);
		rt.anchorMax = new Vector2(0f, 0f);
		rt.pivot = new Vector2(0.5f, 0.5f);
		return t;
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
		discSprite = MakeCircleSprite(false);
		ringSprite = MakeCircleSprite(true);
		joyBaseImg = MakeImage("JoyBase", discSprite, new Color(0.08f, 0.08f, 0.16f, 0.30f), canvasGo.transform);
		joyKnobImg = MakeImage("JoyKnob", discSprite, new Color(0.75f, 0.82f, 1f, 0.65f), canvasGo.transform);
		attackImg = MakeImage("AttackFill", discSprite, Color.clear, canvasGo.transform);
		attackRing = MakeImage("AttackRing", ringSprite, Color.clear, canvasGo.transform);
		attackText = MakeText("AttackLabel", canvasGo.transform);
		interactImg = MakeImage("InteractFill", discSprite, Color.clear, canvasGo.transform);
		interactRing = MakeImage("InteractRing", ringSprite, Color.clear, canvasGo.transform);
		interactText = MakeText("InteractLabel", canvasGo.transform);
		itemsImg = MakeImage("ItemsFill", discSprite, Color.clear, canvasGo.transform);
		itemsRing = MakeImage("ItemsRing", ringSprite, Color.clear, canvasGo.transform);
		itemsText = MakeText("ItemsLabel", canvasGo.transform);
		canvas.enabled = false;
	}

	private static void Place(RectTransform rt, Vector2 guiCenter, float width, float height)
	{
		rt.anchoredPosition = new Vector2(guiCenter.x, Screen.height - guiCenter.y);
		rt.sizeDelta = new Vector2(width, height);
	}

	private static void StyleButton(Image fillImg, Image ringImg, Text label, Vector2 center, float radius, bool pressed, string text)
	{
		Color fill = pressed ? new Color(1f, 0.82f, 0.15f, 0.55f) : new Color(0.08f, 0.08f, 0.16f, 0.45f);
		Color ring = pressed ? new Color(1f, 0.9f, 0.3f, 0.95f) : new Color(0.55f, 0.65f, 1f, 0.75f);
		Color txt = pressed ? new Color(1f, 0.95f, 0.55f, 1f) : Color.white;
		fillImg.color = fill;
		ringImg.color = ring;
		Place(fillImg.rectTransform, center, radius * 2f, radius * 2f);
		Place(ringImg.rectTransform, center, radius * 2f, radius * 2f);
		label.text = text;
		label.color = txt;
		Place(label.rectTransform, center, radius * 3f, radius * 1.4f);
	}

	private void UpdateVisuals(Layout l)
	{
		if (canvas == null)
		{
			return;
		}
		if (!canvas.enabled)
		{
			canvas.enabled = true;
		}
		int fontSize = Mathf.Max(12, Mathf.RoundToInt(0.025f * l.s));
		if (fontSize != lastFontSize)
		{
			lastFontSize = fontSize;
			attackText.fontSize = fontSize;
			interactText.fontSize = fontSize;
			itemsText.fontSize = fontSize;
		}
		bool showMain = !inventoryMode;
		if (joyBaseImg.gameObject.activeSelf != showMain)
		{
			joyBaseImg.gameObject.SetActive(showMain);
			joyKnobImg.gameObject.SetActive(showMain);
			attackImg.gameObject.SetActive(showMain);
			attackRing.gameObject.SetActive(showMain);
			attackText.gameObject.SetActive(showMain);
			interactImg.gameObject.SetActive(showMain);
			interactRing.gameObject.SetActive(showMain);
			interactText.gameObject.SetActive(showMain);
		}
		if (showMain)
		{
			Vector2 basePos = joyBase;
			Vector2 knobPos = joyKnob;
			bool resting = joyFinger == -1;
			if (resting)
			{
				basePos = new Vector2(0.12f * l.w + l.rJoy, l.h - 0.09f * l.s - l.rJoy);
				knobPos = basePos;
			}
			joyBaseImg.color = new Color(0.08f, 0.08f, 0.16f, 0.30f);
			Place(joyBaseImg.rectTransform, basePos, l.rJoy * 2f, l.rJoy * 2f);
			joyKnobImg.color = resting ? new Color(0.75f, 0.82f, 1f, 0.35f) : new Color(0.75f, 0.82f, 1f, 0.65f);
			Place(joyKnobImg.rectTransform, knobPos, l.rJoy * 0.84f, l.rJoy * 0.84f);
			StyleButton(attackImg, attackRing, attackText, l.attackCenter, l.rAttack, heldAttack, OfflineLang.T("touch_attack"));
			StyleButton(interactImg, interactRing, interactText, l.interactCenter, l.rInteract, heldInteract, OfflineLang.T("touch_interact"));
		}
		StyleButton(itemsImg, itemsRing, itemsText, l.itemsCenter, l.rItems, heldItems, OfflineLang.T("touch_items"));
	}

	// ----- Touch capture -----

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
		bool inventoryOpen = false;
		bool gameplay = IsGameplay(gc, out inventoryOpen);
		bool active = gameplay || inventoryOpen;
		inventoryMode = inventoryOpen;
		if (canvas != null && canvas.enabled != active)
		{
			canvas.enabled = active;
		}
		if (Input.simulateMouseWithTouches == gameplay)
		{
			// In gameplay a touch must not fire mouse-based actions (attack/aim); in menus and
			// in the inventory mouse emulation stays on so taps keep working on the UI.
			Input.simulateMouseWithTouches = !gameplay;
		}
		if (!active)
		{
			ResetState();
			return;
		}
		if (inventoryOpen)
		{
			joyFinger = -1;
			attackFinger = -1;
			interactFinger = -1;
			axisX = 0f;
			axisY = 0f;
			heldAttack = false;
			heldInteract = false;
			releaseAttack = false;
			releaseInteract = false;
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
		if (pressItems && f - pressItemsFrame > 2)
		{
			pressItems = false;
		}
		Layout l = GetLayout();
		bool joyFound = false;
		bool attackFound = false;
		bool interactFound = false;
		bool itemsFound = false;
		int count = Input.touchCount;
		for (int idx = 0; idx < count; idx++)
		{
			Touch t = Input.GetTouch(idx);
			Vector2 p = new Vector2(t.position.x, l.h - t.position.y);
			if (t.phase == TouchPhase.Began)
			{
				if (itemsFinger == -1 && (p - l.itemsCenter).magnitude <= l.rItems * 1.35f)
				{
					itemsFinger = t.fingerId;
					pressItems = true;
					pressItemsFrame = f;
					heldItems = true;
				}
				else if (!inventoryOpen && joyFinger == -1 && p.x < 0.42f * l.w && p.y > 0.30f * l.h)
				{
					joyFinger = t.fingerId;
					joyBase = p;
					joyKnob = p;
				}
				else if (!inventoryOpen && attackFinger == -1 && (p - l.attackCenter).magnitude <= l.rAttack * 1.35f)
				{
					attackFinger = t.fingerId;
					pressAttack = true;
					pressAttackFrame = f;
					heldAttack = true;
				}
				else if (!inventoryOpen && interactFinger == -1 && (p - l.interactCenter).magnitude <= l.rInteract * 1.35f)
				{
					interactFinger = t.fingerId;
					pressInteract = true;
					pressInteractFrame = f;
					heldInteract = true;
				}
			}
			if (t.fingerId == joyFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled)
				{
					joyFinger = -1;
				}
				else
				{
					joyFound = true;
					Vector2 d = p - joyBase;
					if (d.magnitude > l.rJoy)
					{
						d = d.normalized * l.rJoy;
					}
					joyKnob = joyBase + d;
					Vector2 a = d / l.rJoy;
					axisX = a.x;
					axisY = a.y;
				}
			}
			else if (t.fingerId == attackFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.attackCenter).magnitude > l.rAttack * 1.9f)
				{
					attackFinger = -1;
				}
				else
				{
					attackFound = true;
				}
			}
			else if (t.fingerId == interactFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.interactCenter).magnitude > l.rInteract * 1.9f)
				{
					interactFinger = -1;
				}
				else
				{
					interactFound = true;
				}
			}
			else if (t.fingerId == itemsFinger)
			{
				if (t.phase == TouchPhase.Ended || t.phase == TouchPhase.Canceled || (p - l.itemsCenter).magnitude > l.rItems * 1.9f)
				{
					itemsFinger = -1;
				}
				else
				{
					itemsFound = true;
				}
			}
		}
		if (joyFinger != -1 && !joyFound)
		{
			joyFinger = -1;
		}
		if (joyFinger == -1)
		{
			axisX = 0f;
			axisY = 0f;
		}
		bool newHeldAttack = attackFinger != -1 && attackFound;
		bool newHeldInteract = interactFinger != -1 && interactFound;
		bool newHeldItems = itemsFinger != -1 && itemsFound;
		if (heldAttack && !newHeldAttack)
		{
			releaseAttack = true;
		}
		if (heldInteract && !newHeldInteract)
		{
			releaseInteract = true;
		}
		heldAttack = newHeldAttack;
		heldInteract = newHeldInteract;
		heldItems = newHeldItems;
		UpdateVisuals(l);
	}
}
