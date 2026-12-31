using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Runtime.Serialization.Formatters.Binary;
using UnityEngine;

public static class IntegratedWorkshopContent
{
	public const string ContentFolder = "IntegratedWorkshopContent";

	private static bool installed;

	public static void Install(GameController gc)
	{
		if (installed)
		{
			return;
		}
		try
		{
			string dataRoot = OfflineSaveStore.DataRoot;
			bool complete = true;
			int failedCopies = 0;
			int chunkPacksCopied = 0;
			int charactersCopied = 0;
#if UNITY_ANDROID && !UNITY_EDITOR
			complete = InstallFromAndroidAssets(dataRoot, out failedCopies, out chunkPacksCopied, out charactersCopied);
#else
			string sourceRoot = Path.Combine(Application.streamingAssetsPath, ContentFolder);
			if (!Directory.Exists(sourceRoot))
			{
				Debug.Log("[IntegratedWorkshopContent] No bundled content found at " + sourceRoot);
				return;
			}
			try
			{
				int failures;
				chunkPacksCopied = InstallCategory(sourceRoot, dataRoot, "ChunkPacks", "ChunkPackDownloads", out failures);
				failedCopies += failures;
			}
			catch (Exception e)
			{
				complete = false;
				Debug.LogError("[IntegratedWorkshopContent] Chunk pack install failed: " + e);
			}
			try
			{
				int failures2;
				charactersCopied = InstallCategory(sourceRoot, dataRoot, "Characters", Path.Combine("CloudData", "Characters"), out failures2);
				failedCopies += failures2;
			}
			catch (Exception e2)
			{
				complete = false;
				Debug.LogError("[IntegratedWorkshopContent] Character install failed: " + e2);
			}
#endif
			if (failedCopies > 0)
			{
				complete = false;
			}
			if (complete)
			{
				installed = true;
				Debug.Log("[IntegratedWorkshopContent] Bundled Workshop content ready: chunk packs copied=" + chunkPacksCopied + ", characters copied=" + charactersCopied);
			}
			else
			{
				Debug.LogError("[IntegratedWorkshopContent] Bundled Workshop content incomplete: chunk packs copied=" + chunkPacksCopied + ", characters copied=" + charactersCopied + ", failed=" + failedCopies + "; will retry on next start");
			}
		}
		catch (Exception e3)
		{
			Debug.LogError("[IntegratedWorkshopContent] Install failed: " + e3);
		}
	}


	/// <summary>
	/// Fills the 16 custom-character slots of the character-select grid with the bundled
	/// Workshop characters (sorted by name) when the slots are empty, and saves the unlock
	/// data. Any custom character already present is kept. Characters beyond 16 stay
	/// available through Character Creation > Load Character (all are in CloudData/Characters).
	/// </summary>
	public static void FillCustomCharacterSlots(GameController gc)
	{
		try
		{
			if (gc == null || gc.sessionDataBig == null || gc.sessionDataBig.customCharacterSlots == null)
			{
				return;
			}
			if (gc.sessionDataBig.customCharacterSlotsDetails == null)
			{
				gc.sessionDataBig.customCharacterSlotsDetails = new List<SaveCharacterData>();
			}
			List<string> slots = gc.sessionDataBig.customCharacterSlots;
			List<SaveCharacterData> details = gc.sessionDataBig.customCharacterSlotsDetails;
			while (details.Count < 16)
			{
				details.Add(new SaveCharacterData());
			}
			string charactersRoot = Path.Combine(Path.Combine(OfflineSaveStore.DataRoot, "CloudData"), "Characters");
			if (!Directory.Exists(charactersRoot))
			{
				return;
			}
			string[] dirs = Directory.GetDirectories(charactersRoot);
			Array.Sort(dirs, StringComparer.Ordinal);
			bool changed = false;
			int filled = 0;
			for (int d = 0; d < dirs.Length; d++)
			{
				string name = Path.GetFileName(dirs[d]);
				if (string.IsNullOrEmpty(name))
				{
					continue;
				}
				string dat = Path.Combine(dirs[d], name + ".dat");
				if (!File.Exists(dat))
				{
					continue;
				}
				bool already = false;
				for (int i = 0; i < slots.Count; i++)
				{
					if (slots[i] == name)
					{
						already = true;
						break;
					}
				}
				if (already)
				{
					continue;
				}
				int free = -1;
				for (int i = 0; i < 16 && i < slots.Count; i++)
				{
					if (string.IsNullOrEmpty(slots[i]))
					{
						free = i;
						break;
					}
				}
				if (free < 0)
				{
					break;
				}
				SaveCharacterData data = null;
				try
				{
					using (FileStream fs = File.OpenRead(dat))
					{
						BinaryFormatter formatter = new BinaryFormatter();
						data = (SaveCharacterData)formatter.Deserialize(fs);
					}
				}
				catch (Exception)
				{
					continue;
				}
				if (data == null)
				{
					continue;
				}
				while (slots.Count <= free)
				{
					slots.Add("");
				}
				while (details.Count <= free)
				{
					details.Add(new SaveCharacterData());
				}
				slots[free] = name;
				details[free] = data;
				changed = true;
				filled++;
			}
			if (changed)
			{
				Debug.Log("[IntegratedWorkshopContent] Custom character slots filled from bundled characters: " + filled);
				try
				{
					gc.unlocks.SaveUnlockData(consoleCheck: false);
				}
				catch (Exception)
				{
				}
			}
		}
		catch (Exception e)
		{
			Debug.LogError("[IntegratedWorkshopContent] FillCustomCharacterSlots failed: " + e);
		}
	}

	private static int InstallCategory(string sourceRoot, string dataRoot, string sourceCategory, string destinationCategory, out int failed)
	{
		failed = 0;
		string categorySource = Path.Combine(sourceRoot, sourceCategory);
		if (!Directory.Exists(categorySource))
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] Missing bundled category folder: " + categorySource);
			return 0;
		}
		string categoryDestination = Path.Combine(dataRoot, destinationCategory);
		try
		{
			Directory.CreateDirectory(categoryDestination);
		}
		catch (Exception e)
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] Could not create destination folder " + categoryDestination + ": " + e.Message);
			return 0;
		}
		int copied = 0;
		string[] directories = Directory.GetDirectories(categorySource);
		for (int i = 0; i < directories.Length; i++)
		{
			string folderName = Path.GetFileName(directories[i]);
			string fileName = folderName + ".dat";
			string sourceFile = Path.Combine(directories[i], fileName);
			string sourceGzip = sourceFile + ".gz";
			if (!File.Exists(sourceFile) && !File.Exists(sourceGzip))
			{
				continue;
			}
			string targetDirectory = Path.Combine(categoryDestination, folderName);
			string targetFile = Path.Combine(targetDirectory, fileName);
			string tempFile = targetFile + ".tmp";
			if (File.Exists(targetFile))
			{
				TryDelete(tempFile);
				continue;
			}
			string sourceUsed = File.Exists(sourceFile) ? sourceFile : sourceGzip;
			try
			{
				Directory.CreateDirectory(targetDirectory);
				if (File.Exists(sourceFile))
				{
					File.Copy(sourceFile, tempFile, true);
				}
				else
				{
					DecompressToFile(sourceGzip, tempFile);
				}
				if (File.Exists(targetFile))
				{
					TryDelete(tempFile);
					continue;
				}
				File.Move(tempFile, targetFile);
				copied++;
			}
			catch (Exception e2)
			{
				failed++;
				TryDelete(tempFile);
				Debug.LogError("[IntegratedWorkshopContent] Could not install " + sourceUsed + " to " + targetFile + ": " + e2.Message);
			}
		}
		return copied;
	}

#if UNITY_ANDROID && !UNITY_EDITOR
	private static bool InstallFromAndroidAssets(string dataRoot, out int failedCopies, out int chunkPacksCopied, out int charactersCopied)
	{
		failedCopies = 0;
		chunkPacksCopied = 0;
		charactersCopied = 0;
		bool complete = true;
		AndroidJavaObject assets = null;
		try
		{
			using (AndroidJavaClass player = new AndroidJavaClass("com.unity3d.player.UnityPlayer"))
			using (AndroidJavaObject activity = player.GetStatic<AndroidJavaObject>("currentActivity"))
			{
				assets = activity.Call<AndroidJavaObject>("getAssets");
			}
			if (assets == null)
			{
				Debug.LogError("[IntegratedWorkshopContent] Android AssetManager unavailable");
				return false;
			}
			try
			{
				int failures;
				chunkPacksCopied = InstallCategoryAndroid(assets, dataRoot, "ChunkPacks", "ChunkPackDownloads", out failures);
				failedCopies += failures;
			}
			catch (Exception e)
			{
				complete = false;
				Debug.LogError("[IntegratedWorkshopContent] Android chunk pack install failed: " + e);
			}
			try
			{
				int failures2;
				charactersCopied = InstallCategoryAndroid(assets, dataRoot, "Characters", Path.Combine("CloudData", "Characters"), out failures2);
				failedCopies += failures2;
			}
			catch (Exception e2)
			{
				complete = false;
				Debug.LogError("[IntegratedWorkshopContent] Android character install failed: " + e2);
			}
		}
		catch (Exception e3)
		{
			complete = false;
			Debug.LogError("[IntegratedWorkshopContent] Android install failed: " + e3);
		}
		finally
		{
			if (assets != null)
			{
				try
				{
					assets.Dispose();
				}
				catch (Exception)
				{
				}
			}
		}
		return complete;
	}

	private static int InstallCategoryAndroid(AndroidJavaObject assets, string dataRoot, string sourceCategory, string destinationCategory, out int failed)
	{
		failed = 0;
		string categoryPath = ContentFolder + "/" + sourceCategory;
		string[] folders;
		try
		{
			folders = assets.Call<string[]>("list", categoryPath);
		}
		catch (Exception e)
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] Could not list Android assets " + categoryPath + ": " + e.Message);
			return 0;
		}
		if (folders == null || folders.Length == 0)
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] No Android asset folders found in " + categoryPath);
			return 0;
		}
		string categoryDestination = Path.Combine(dataRoot, destinationCategory);
		try
		{
			Directory.CreateDirectory(categoryDestination);
		}
		catch (Exception e)
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] Could not create destination folder " + categoryDestination + ": " + e.Message);
			return 0;
		}
		int copied = 0;
		int foundAssets = 0;
		for (int i = 0; i < folders.Length; i++)
		{
			string folderName = folders[i];
			if (string.IsNullOrEmpty(folderName))
			{
				continue;
			}
			string folderAssetPath = categoryPath + "/" + folderName;
			string[] files;
			try
			{
				files = assets.Call<string[]>("list", folderAssetPath);
			}
			catch (Exception)
			{
				continue;
			}
			if (files == null)
			{
				continue;
			}
			string gzipName = folderName + ".dat.gz";
			string plainName = folderName + ".dat";
			string assetFile = null;
			bool isGzip = false;
			for (int j = 0; j < files.Length; j++)
			{
				if (files[j] == gzipName)
				{
					assetFile = folderAssetPath + "/" + gzipName;
					isGzip = true;
					break;
				}
				if (files[j] == plainName)
				{
					assetFile = folderAssetPath + "/" + plainName;
					isGzip = false;
				}
			}
			if (assetFile == null)
			{
				continue;
			}
			foundAssets++;
			string fileName = folderName + ".dat";
			string targetDirectory = Path.Combine(categoryDestination, folderName);
			string targetFile = Path.Combine(targetDirectory, fileName);
			string tempFile = targetFile + ".tmp";
			if (File.Exists(targetFile))
			{
				TryDelete(tempFile);
				continue;
			}
			try
			{
				Directory.CreateDirectory(targetDirectory);
				byte[] data = ReadAndroidAsset(assets, assetFile);
				if (isGzip)
				{
					using (MemoryStream input = new MemoryStream(data))
					using (FileStream output = File.Create(tempFile))
					using (GZipStream gzip = new GZipStream(input, CompressionMode.Decompress))
					{
						gzip.CopyTo(output);
					}
				}
				else
				{
					File.WriteAllBytes(tempFile, data);
				}
				if (File.Exists(targetFile))
				{
					TryDelete(tempFile);
					continue;
				}
				File.Move(tempFile, targetFile);
				copied++;
			}
			catch (Exception e2)
			{
				failed++;
				TryDelete(tempFile);
				Debug.LogError("[IntegratedWorkshopContent] Could not install " + assetFile + " to " + targetFile + ": " + e2.Message);
			}
		}
		if (foundAssets == 0)
		{
			failed = 1;
			Debug.LogError("[IntegratedWorkshopContent] No Android asset files found in " + categoryPath);
		}
		return copied;
	}

	private static byte[] ReadAndroidAsset(AndroidJavaObject assets, string assetPath)
	{
		AndroidJavaObject stream = null;
		try
		{
			stream = assets.Call<AndroidJavaObject>("open", assetPath);
			if (stream == null)
			{
				throw new IOException("AssetManager.open returned null for " + assetPath);
			}
			using (MemoryStream output = new MemoryStream())
			{
				byte[] buffer = new byte[65536];
				while (true)
				{
					int read = stream.Call<int>("read", buffer);
					if (read <= 0)
					{
						break;
					}
					output.Write(buffer, 0, read);
				}
				return output.ToArray();
			}
		}
		finally
		{
			if (stream != null)
			{
				try
				{
					stream.Call("close");
				}
				catch (Exception)
				{
				}
				stream.Dispose();
			}
		}
	}
#endif

	private static void DecompressToFile(string source, string target)
	{
		using (FileStream input = File.OpenRead(source))
		using (FileStream output = File.Create(target))
		using (GZipStream gzip = new GZipStream(input, CompressionMode.Decompress))
		{
			gzip.CopyTo(output);
		}
	}

	private static void TryDelete(string path)
	{
		try
		{
			if (File.Exists(path))
			{
				File.Delete(path);
			}
		}
		catch (Exception)
		{
		}
	}
}
