using UnityEngine;

public class MeleeColliders : MonoBehaviour
{
	public GameController gc;

	public Transform tr;

	public GameObject go;

	public Transform meleeTr;

	public Transform arm1Tr;

	public Transform meleeHitboxTr;

	public float myScale;

	public GameObject fistCollider1;

	public GameObject fistCollider2;

	public GameObject fistCollider3;

	public GameObject fistCollider4;

	public GameObject fistCollider5;

	public GameObject fistCollider6;

	public GameObject fistCollider7;

	public GameObject fistCollider8;

	public GameObject fistCollider9;

	public GameObject fistCollider10;

	public GameObject stabCollider1;

	public GameObject stabCollider2;

	public GameObject stabCollider3;

	public GameObject stabCollider4;

	public GameObject stabCollider5;

	public GameObject swingCollider1;

	public GameObject swingCollider2;

	public GameObject swingCollider3;

	public GameObject swingCollider4;

	public GameObject swingCollider5;

	public BoxCollider2D boxCollider1;

	public BoxCollider2D boxCollider2;

	public BoxCollider2D boxCollider3;

	public BoxCollider2D boxCollider4;

	public BoxCollider2D boxCollider5;

	public Transform fistTr;

	public Transform stabTr;

	public Transform swingTr;

	public Melee melee;

	public MeleeHitbox meleeHitbox;

	private void Awake()
	{
		gc = GameController.gameController;
		tr = base.transform;
		go = base.gameObject;
		meleeTr = tr.parent.GetChild(0).transform;
		arm1Tr = tr.parent.GetChild(0).GetChild(0).transform;
		fistTr = tr.GetChild(0).transform;
		stabTr = tr.GetChild(1).transform;
		swingTr = tr.GetChild(2).transform;
		fistCollider1 = fistTr.GetChild(0).gameObject;
		fistCollider2 = fistTr.GetChild(1).gameObject;
		fistCollider3 = fistTr.GetChild(2).gameObject;
		fistCollider4 = fistTr.GetChild(3).gameObject;
		fistCollider5 = fistTr.GetChild(4).gameObject;
		fistCollider6 = fistTr.GetChild(5).gameObject;
		fistCollider7 = fistTr.GetChild(6).gameObject;
		fistCollider8 = fistTr.GetChild(7).gameObject;
		fistCollider9 = fistTr.GetChild(8).gameObject;
		fistCollider10 = fistTr.GetChild(9).gameObject;
		stabCollider1 = stabTr.GetChild(0).gameObject;
		stabCollider2 = stabTr.GetChild(1).gameObject;
		stabCollider3 = stabTr.GetChild(2).gameObject;
		stabCollider4 = stabTr.GetChild(3).gameObject;
		stabCollider5 = stabTr.GetChild(4).gameObject;
		swingCollider1 = swingTr.GetChild(0).gameObject;
		swingCollider2 = swingTr.GetChild(1).gameObject;
		swingCollider3 = swingTr.GetChild(2).gameObject;
		swingCollider4 = swingTr.GetChild(3).gameObject;
		swingCollider5 = swingTr.GetChild(4).gameObject;
		meleeHitbox = arm1Tr.GetChild(0).GetComponent<MeleeHitbox>();
		meleeHitboxTr = meleeHitbox.transform;
		melee = meleeTr.GetComponent<Melee>();
	}

	private void OnDisable()
	{
		if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
		if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
		if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
		if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
		if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
		if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
		if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
		if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
		if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
		if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
		if (stabCollider1.activeSelf) { stabCollider1.SetActive(value: false); }
		if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
		if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
		if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
		if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
		if (swingCollider1.activeSelf) { swingCollider1.SetActive(value: false); }
		if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
		if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
		if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
		if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
	}

	private void FixedUpdate()
	{
		myScale = meleeTr.localScale.x;
		switch (melee.animClass)
		{
		case "Fist":
			tr.position = arm1Tr.position;
			if (fistTr.localEulerAngles.z != 0f)
			{
				fistTr.localEulerAngles = Vector3.zero;
			}
			if (myScale < 1.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.3f && myScale < 1.5f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.5f && myScale < 1.7f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.7f && myScale < 1.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.9f && myScale < 2.1f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.1f && myScale < 2.3f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.3f && myScale < 2.5f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.5f && myScale < 2.7f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.7f && myScale < 2.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (!fistCollider10.activeSelf) { fistCollider10.SetActive(value: true); }
			}
			break;
		case "Claw":
			tr.position = arm1Tr.position;
			if (fistTr.localEulerAngles.z != 315f)
			{
				fistTr.localEulerAngles = new Vector3(0f, 0f, 315f);
			}
			if (myScale < 1.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.3f && myScale < 1.5f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.5f && myScale < 1.7f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.7f && myScale < 1.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.9f && myScale < 2.1f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.1f && myScale < 2.3f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.3f && myScale < 2.5f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.5f && myScale < 2.7f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.7f && myScale < 2.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.9f)
			{
				if (fistCollider1.activeSelf) { fistCollider1.SetActive(value: false); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (!fistCollider10.activeSelf) { fistCollider10.SetActive(value: true); }
			}
			break;
		case "Stab":
			tr.position = meleeHitboxTr.position;
			if (myScale < 1.15f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.15f && myScale < 1.25f)
			{
				if (stabCollider1.activeSelf) { stabCollider1.SetActive(value: false); }
				if (!stabCollider2.activeSelf) { stabCollider2.SetActive(value: true); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.25f && myScale < 1.35f)
			{
				if (stabCollider1.activeSelf) { stabCollider1.SetActive(value: false); }
				if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
				if (!stabCollider3.activeSelf) { stabCollider3.SetActive(value: true); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.35f && myScale < 1.45f)
			{
				if (stabCollider1.activeSelf) { stabCollider1.SetActive(value: false); }
				if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (!stabCollider4.activeSelf) { stabCollider4.SetActive(value: true); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.45f)
			{
				if (stabCollider1.activeSelf) { stabCollider1.SetActive(value: false); }
				if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (!stabCollider5.activeSelf) { stabCollider5.SetActive(value: true); }
			}
			break;
		case "Swing":
			tr.position = arm1Tr.position;
			if (myScale < 1.15f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.15f && myScale < 1.25f)
			{
				if (swingCollider1.activeSelf) { swingCollider1.SetActive(value: false); }
				if (!swingCollider2.activeSelf) { swingCollider2.SetActive(value: true); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.25f && myScale < 1.35f)
			{
				if (swingCollider1.activeSelf) { swingCollider1.SetActive(value: false); }
				if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
				if (!swingCollider3.activeSelf) { swingCollider3.SetActive(value: true); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.35f && myScale < 1.45f)
			{
				if (swingCollider1.activeSelf) { swingCollider1.SetActive(value: false); }
				if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (!swingCollider4.activeSelf) { swingCollider4.SetActive(value: true); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.45f)
			{
				if (swingCollider1.activeSelf) { swingCollider1.SetActive(value: false); }
				if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (!swingCollider5.activeSelf) { swingCollider5.SetActive(value: true); }
			}
			break;
		case "FistLunge":
			tr.position = arm1Tr.position;
			if (fistTr.localEulerAngles.z != 0f)
			{
				fistTr.localEulerAngles = Vector3.zero;
			}
			if (myScale < 1.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.3f && myScale < 1.5f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.5f && myScale < 1.7f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.7f && myScale < 1.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.9f && myScale < 2.1f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.1f && myScale < 2.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.3f && myScale < 2.5f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.5f && myScale < 2.7f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.7f && myScale < 2.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (!fistCollider10.activeSelf) { fistCollider10.SetActive(value: true); }
			}
			break;
		case "ClawLunge":
			tr.position = arm1Tr.position;
			if (fistTr.localEulerAngles.z != 315f)
			{
				fistTr.localEulerAngles = new Vector3(0f, 0f, 315f);
			}
			if (myScale < 1.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (fistCollider2.activeSelf) { fistCollider2.SetActive(value: false); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.3f && myScale < 1.5f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (fistCollider3.activeSelf) { fistCollider3.SetActive(value: false); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.5f && myScale < 1.7f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (fistCollider4.activeSelf) { fistCollider4.SetActive(value: false); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.7f && myScale < 1.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (fistCollider5.activeSelf) { fistCollider5.SetActive(value: false); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 1.9f && myScale < 2.1f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (fistCollider6.activeSelf) { fistCollider6.SetActive(value: false); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.1f && myScale < 2.3f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (fistCollider7.activeSelf) { fistCollider7.SetActive(value: false); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.3f && myScale < 2.5f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (fistCollider8.activeSelf) { fistCollider8.SetActive(value: false); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.5f && myScale < 2.7f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (fistCollider9.activeSelf) { fistCollider9.SetActive(value: false); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.7f && myScale < 2.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (fistCollider10.activeSelf) { fistCollider10.SetActive(value: false); }
			}
			else if (myScale >= 2.9f)
			{
				if (!fistCollider1.activeSelf) { fistCollider1.SetActive(value: true); }
				if (!fistCollider2.activeSelf) { fistCollider2.SetActive(value: true); }
				if (!fistCollider3.activeSelf) { fistCollider3.SetActive(value: true); }
				if (!fistCollider4.activeSelf) { fistCollider4.SetActive(value: true); }
				if (!fistCollider5.activeSelf) { fistCollider5.SetActive(value: true); }
				if (!fistCollider6.activeSelf) { fistCollider6.SetActive(value: true); }
				if (!fistCollider7.activeSelf) { fistCollider7.SetActive(value: true); }
				if (!fistCollider8.activeSelf) { fistCollider8.SetActive(value: true); }
				if (!fistCollider9.activeSelf) { fistCollider9.SetActive(value: true); }
				if (!fistCollider10.activeSelf) { fistCollider10.SetActive(value: true); }
			}
			break;
		case "StabLunge":
			tr.position = meleeHitboxTr.position;
			if (myScale < 1.15f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (stabCollider2.activeSelf) { stabCollider2.SetActive(value: false); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.15f && myScale < 1.25f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (!stabCollider2.activeSelf) { stabCollider2.SetActive(value: true); }
				if (stabCollider3.activeSelf) { stabCollider3.SetActive(value: false); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.25f && myScale < 1.35f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (!stabCollider2.activeSelf) { stabCollider2.SetActive(value: true); }
				if (!stabCollider3.activeSelf) { stabCollider3.SetActive(value: true); }
				if (stabCollider4.activeSelf) { stabCollider4.SetActive(value: false); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.35f && myScale < 1.45f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (!stabCollider2.activeSelf) { stabCollider2.SetActive(value: true); }
				if (!stabCollider3.activeSelf) { stabCollider3.SetActive(value: true); }
				if (!stabCollider4.activeSelf) { stabCollider4.SetActive(value: true); }
				if (stabCollider5.activeSelf) { stabCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.45f)
			{
				if (!stabCollider1.activeSelf) { stabCollider1.SetActive(value: true); }
				if (!stabCollider2.activeSelf) { stabCollider2.SetActive(value: true); }
				if (!stabCollider3.activeSelf) { stabCollider3.SetActive(value: true); }
				if (!stabCollider4.activeSelf) { stabCollider4.SetActive(value: true); }
				if (!stabCollider5.activeSelf) { stabCollider5.SetActive(value: true); }
			}
			break;
		case "SwingLunge":
			tr.position = arm1Tr.position;
			if (myScale < 1.15f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (swingCollider2.activeSelf) { swingCollider2.SetActive(value: false); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.15f && myScale < 1.25f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (!swingCollider2.activeSelf) { swingCollider2.SetActive(value: true); }
				if (swingCollider3.activeSelf) { swingCollider3.SetActive(value: false); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.25f && myScale < 1.35f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (!swingCollider2.activeSelf) { swingCollider2.SetActive(value: true); }
				if (!swingCollider3.activeSelf) { swingCollider3.SetActive(value: true); }
				if (swingCollider4.activeSelf) { swingCollider4.SetActive(value: false); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.35f && myScale < 1.45f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (!swingCollider2.activeSelf) { swingCollider2.SetActive(value: true); }
				if (!swingCollider3.activeSelf) { swingCollider3.SetActive(value: true); }
				if (!swingCollider4.activeSelf) { swingCollider4.SetActive(value: true); }
				if (swingCollider5.activeSelf) { swingCollider5.SetActive(value: false); }
			}
			else if (myScale >= 1.45f)
			{
				if (!swingCollider1.activeSelf) { swingCollider1.SetActive(value: true); }
				if (!swingCollider2.activeSelf) { swingCollider2.SetActive(value: true); }
				if (!swingCollider3.activeSelf) { swingCollider3.SetActive(value: true); }
				if (!swingCollider4.activeSelf) { swingCollider4.SetActive(value: true); }
				if (!swingCollider5.activeSelf) { swingCollider5.SetActive(value: true); }
			}
			break;
		}
	}
}
