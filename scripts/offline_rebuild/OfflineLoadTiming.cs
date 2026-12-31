using System.Globalization;
using System.IO;
using UnityEngine;

/// <summary>
/// Optional load-phase timing log for on-device diagnosis. It is active only while the file
/// "loadtiming.on" exists in OfflineSaveStore.DataRoot and appends lines
/// "&lt;realtime seconds&gt; &lt;label&gt; [#seq]" to "loadtiming.txt" in the same folder.
/// No effect (one cached File.Exists check per 0.5 s) when the flag file is absent.
/// </summary>
public static class OfflineLoadTiming
{
	private static string path;
	private static string flag;
	private static bool cached;
	private static float nextCheck;
	private static int seq;

	public static bool Active
	{
		get
		{
			try
			{
				float now = Time.realtimeSinceStartup;
				if (path == null)
				{
					string root = OfflineSaveStore.DataRoot;
					if (string.IsNullOrEmpty(root))
					{
						return false;
					}
					path = Path.Combine(root, "loadtiming.txt");
					flag = Path.Combine(root, "loadtiming.on");
				}
				if (now >= nextCheck)
				{
					nextCheck = now + 0.5f;
					cached = File.Exists(flag);
				}
				return cached;
			}
			catch
			{
				return false;
			}
		}
	}

	public static void Mark(string label)
	{
		try
		{
			if (!Active)
			{
				return;
			}
			seq++;
			File.AppendAllText(path, string.Format(CultureInfo.InvariantCulture, "{0:0.00} {1} [{2}]\n", Time.realtimeSinceStartup, label, seq));
		}
		catch
		{
		}
	}
}
