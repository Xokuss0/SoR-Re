using UnityEngine;

/// <summary>
/// Shared IMGUI overlay component for offline features.
/// The owning component supplies the draw callback; the overlay is enabled
/// only while something must be drawn, so normal gameplay has no OnGUI event.
/// </summary>
public interface IOfflineOverlayOwner
{
	void DrawOverlayGUI();
}

public class OfflineOverlay : MonoBehaviour
{
	public IOfflineOverlayOwner owner;

	private void OnGUI()
	{
		if (owner != null)
		{
			owner.DrawOverlayGUI();
		}
	}
}
