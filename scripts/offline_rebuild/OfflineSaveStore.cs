using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.Serialization.Formatters.Binary;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

/// <summary>
/// Separate local save system for the rebuilt (Steam-free) client.
/// All save reads and writes go through this class.
/// Layout: &lt;data root&gt;/saves/{game,settings,tech,unlocks}/&lt;name&gt;.ssvsave (.bak = previous file).
/// File format: line 1 "SSVSAVE", line 2 format version ("1"), then UTF-8 JSON with metadata and
/// a base64 NRBF payload plus SHA-256 (lossless payload, readable metadata).
/// </summary>
public static class OfflineSaveStore
{
	public const string Magic = "SSVSAVE";
	public const int FormatVersion = 1;
	public const string DefaultPort = "27015";
	public const int MaxRecentAddresses = 5;
	public const string FolderName = "StreetsOfRogue-Rebuild";

	private static string dataRoot;
	private static string legacyRoot;
	private static bool initialized;
	private static string playerId;
	private static ulong playerIdHash;
	private static readonly List<string> recentAddresses = new List<string>();
	private static bool addressesLoaded;
	private static readonly HashSet<string> achievements = new HashSet<string>();
	private static bool achievementsLoaded;
	private static string modsHash;
	private static string statusMessage = "";
	private static float statusMessageUntil;
	private static bool migrationPromptOffered;

	public static bool MigrationPromptPending;
	public static bool MigrationDoneThisRun;

	public static string DataRoot
	{
		get
		{
			if (string.IsNullOrEmpty(dataRoot))
			{
				ComputeRoots();
			}
			return dataRoot;
		}
	}

	public static string LegacyRoot
	{
		get
		{
			ComputeRoots();
			return legacyRoot;
		}
	}

	private static void ComputeRoots()
	{
		if (!string.IsNullOrEmpty(dataRoot))
		{
			return;
		}
		try
		{
			legacyRoot = Application.persistentDataPath;
		}
		catch
		{
			legacyRoot = "";
		}
		string baseDir = Environment.GetEnvironmentVariable("XDG_DATA_HOME");
		if (Application.isMobilePlatform)
		{
			// Android/iOS sandbox: persistentDataPath is the writable application data directory.
			try
			{
				baseDir = Application.persistentDataPath;
			}
			catch
			{
				baseDir = "";
			}
		}
		if (string.IsNullOrEmpty(baseDir))
		{
			try
			{
				baseDir = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
			}
			catch
			{
				baseDir = "";
			}
		}
		if (string.IsNullOrEmpty(baseDir))
		{
			baseDir = legacyRoot;
		}
		if (string.IsNullOrEmpty(baseDir))
		{
			string home = Environment.GetEnvironmentVariable("HOME");
			if (string.IsNullOrEmpty(home))
			{
				home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
			}
			baseDir = Path.Combine(home, ".local", "share");
		}
		dataRoot = Path.Combine(baseDir, FolderName);
	}

	public static string StatusMessage => statusMessage;

	public static float StatusMessageUntil => statusMessageUntil;

	public static void SetStatus(string message, float seconds = 6f)
	{
		statusMessage = message ?? "";
		statusMessageUntil = Time.realtimeSinceStartup + seconds;
	}

	public static void Initialize()
	{
		if (initialized)
		{
			return;
		}
		initialized = true;
		ComputeRoots();
		try
		{
			EnsureDir(Path.Combine(DataRoot, "saves"));
			EnsureDir(Path.Combine(DataRoot, "saves", "game"));
			EnsureDir(Path.Combine(DataRoot, "saves", "settings"));
			EnsureDir(Path.Combine(DataRoot, "saves", "tech"));
			EnsureDir(Path.Combine(DataRoot, "saves", "unlocks"));
			EnsureDir(Path.Combine(DataRoot, "CloudData"));
			EnsureDir(Path.Combine(DataRoot, "BackupData"));
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not create data directories: " + e.Message);
		}
		LoadOrCreateIdentity();
		int copied = CopyLegacyContent();
		Debug.Log("[OfflineSave] New save root: " + DataRoot);
		Debug.Log("[OfflineSave] Steam save folder (read-only, never written): " + LegacyRoot);
		if (copied > 0)
		{
			Debug.Log("[OfflineSave] Existing mods/content copied from Steam folder (source untouched): " + copied + " file(s)");
		}
		Debug.Log("[OfflineSave] Local player identity: " + playerId + " (no SteamID)");
		PrepareMigrationPrompt();
	}

	private static void EnsureDir(string path)
	{
		if (!Directory.Exists(path))
		{
			Directory.CreateDirectory(path);
		}
	}

	private static string GetNowUtc()
	{
		return DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture);
	}

	private static string Sha256Hex(byte[] data)
	{
		using (SHA256 sha = SHA256.Create())
		{
			byte[] hash = sha.ComputeHash(data);
			StringBuilder sb = new StringBuilder(hash.Length * 2);
			for (int i = 0; i < hash.Length; i++)
			{
				sb.Append(hash[i].ToString("x2", CultureInfo.InvariantCulture));
			}
			return sb.ToString();
		}
	}

	private static string Sha256Hex(string text)
	{
		return Sha256Hex(Encoding.UTF8.GetBytes(text));
	}

	private static string Escape(string value)
	{
		if (value == null)
		{
			return "";
		}
		StringBuilder sb = new StringBuilder(value.Length + 8);
		for (int i = 0; i < value.Length; i++)
		{
			char c = value[i];
			switch (c)
			{
			case '\\':
				sb.Append("\\\\");
				break;
			case '"':
				sb.Append("\\\"");
				break;
			case '\n':
				sb.Append("\\n");
				break;
			case '\r':
				sb.Append("\\r");
				break;
			case '\t':
				sb.Append("\\t");
				break;
			default:
				if (c < ' ')
				{
					sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
				}
				else
				{
					sb.Append(c);
				}
				break;
			}
		}
		return sb.ToString();
	}

	private static string Unescape(string value)
	{
		if (value == null || value.IndexOf('\\') < 0)
		{
			return value ?? "";
		}
		StringBuilder sb = new StringBuilder(value.Length);
		for (int i = 0; i < value.Length; i++)
		{
			char c = value[i];
			if (c != '\\' || i + 1 >= value.Length)
			{
				sb.Append(c);
				continue;
			}
			i++;
			char n = value[i];
			switch (n)
			{
			case 'n':
				sb.Append('\n');
				break;
			case 'r':
				sb.Append('\r');
				break;
			case 't':
				sb.Append('\t');
				break;
			case 'u':
				if (i + 4 < value.Length)
				{
					int code;
					if (int.TryParse(value.Substring(i + 1, 4), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out code))
					{
						sb.Append((char)code);
						i += 4;
					}
				}
				break;
			default:
				sb.Append(n);
				break;
			}
		}
		return sb.ToString();
	}

	private static string ExtractJsonString(string json, string key)
	{
		if (string.IsNullOrEmpty(json))
		{
			return null;
		}
		string marker = "\"" + key + "\"";
		int idx = json.IndexOf(marker, StringComparison.Ordinal);
		if (idx < 0)
		{
			return null;
		}
		int i = idx + marker.Length;
		while (i < json.Length && (json[i] == ' ' || json[i] == '\t' || json[i] == '\r' || json[i] == '\n'))
		{
			i++;
		}
		if (i >= json.Length || json[i] != ':')
		{
			return null;
		}
		i++;
		while (i < json.Length && (json[i] == ' ' || json[i] == '\t' || json[i] == '\r' || json[i] == '\n'))
		{
			i++;
		}
		if (i >= json.Length || json[i] != '"')
		{
			return null;
		}
		i++;
		StringBuilder raw = new StringBuilder();
		while (i < json.Length)
		{
			char c = json[i];
			if (c == '\\' && i + 1 < json.Length)
			{
				raw.Append(c);
				raw.Append(json[i + 1]);
				i += 2;
				continue;
			}
			if (c == '"')
			{
				break;
			}
			raw.Append(c);
			i++;
		}
		return Unescape(raw.ToString());
	}

	private static List<string> ExtractJsonStringArray(string json, string key)
	{
		List<string> list = new List<string>();
		if (string.IsNullOrEmpty(json))
		{
			return list;
		}
		string marker = "\"" + key + "\"";
		int idx = json.IndexOf(marker, StringComparison.Ordinal);
		if (idx < 0)
		{
			return list;
		}
		int start = json.IndexOf('[', idx + marker.Length);
		if (start < 0)
		{
			return list;
		}
		int i = start + 1;
		while (i < json.Length)
		{
			char c = json[i];
			if (c == ']')
			{
				break;
			}
			if (c != '"')
			{
				i++;
				continue;
			}
			i++;
			StringBuilder raw = new StringBuilder();
			while (i < json.Length)
			{
				char d = json[i];
				if (d == '\\' && i + 1 < json.Length)
				{
					raw.Append(d);
					raw.Append(json[i + 1]);
					i += 2;
					continue;
				}
				if (d == '"')
				{
					break;
				}
				raw.Append(d);
				i++;
			}
			i++;
			list.Add(Unescape(raw.ToString()));
		}
		return list;
	}

	private static bool ParseHeader(string text, out string json)
	{
		json = null;
		if (string.IsNullOrEmpty(text))
		{
			return false;
		}
		int line1 = text.IndexOf('\n');
		if (line1 < 0)
		{
			return false;
		}
		string magic = text.Substring(0, line1).TrimEnd('\r', ' ', '\t');
		if (magic != Magic)
		{
			return false;
		}
		int line2 = text.IndexOf('\n', line1 + 1);
		if (line2 < 0)
		{
			return false;
		}
		string versionText = text.Substring(line1 + 1, line2 - line1 - 1).Trim();
		int version;
		if (!int.TryParse(versionText, NumberStyles.Integer, CultureInfo.InvariantCulture, out version))
		{
			return false;
		}
		if (version != FormatVersion)
		{
			return false;
		}
		json = text.Substring(line2 + 1);
		return true;
	}

	private static string BuildHeader(string json)
	{
		return Magic + "\n" + FormatVersion.ToString(CultureInfo.InvariantCulture) + "\n" + json;
	}

	private static void WriteAtomic(string path, string text)
	{
		string dir = Path.GetDirectoryName(path);
		if (!string.IsNullOrEmpty(dir))
		{
			EnsureDir(dir);
		}
		string tmp = path + ".tmp";
		File.WriteAllText(tmp, text, new UTF8Encoding(false));
		string bak = path + ".bak";
		try
		{
			if (File.Exists(path))
			{
				try
				{
					File.Replace(tmp, path, bak, true);
				}
				catch
				{
					File.Copy(path, bak, true);
					File.Delete(path);
					File.Move(tmp, path);
				}
			}
			else
			{
				File.Move(tmp, path);
			}
		}
		finally
		{
			try
			{
				if (File.Exists(tmp))
				{
					File.Delete(tmp);
				}
			}
			catch
			{
			}
		}
	}

	private static byte[] SerializeNrbf(object data)
	{
		BinaryFormatter formatter = new BinaryFormatter();
		using (MemoryStream stream = new MemoryStream())
		{
			formatter.Serialize(stream, data);
			return stream.ToArray();
		}
	}

	private static object DeserializeNrbf(byte[] raw)
	{
		BinaryFormatter formatter = new BinaryFormatter();
		using (MemoryStream stream = new MemoryStream(raw))
		{
			return formatter.Deserialize(stream);
		}
	}

	private static string RecordPath(string kind, string name)
	{
		return Path.Combine(DataRoot, "saves", kind, name + ".ssvsave");
	}

	private static string BuildRecordJson(string kind, string name, object data, string summaryJson)
	{
		byte[] raw = SerializeNrbf(data);
		string base64 = Convert.ToBase64String(raw);
		string hash = Sha256Hex(raw);
		StringBuilder sb = new StringBuilder(4096);
		sb.Append("{\n");
		sb.Append("  \"format\": \"StreetsOfRogue-Rebuild-Save\",\n");
		sb.Append("  \"version\": ").Append(FormatVersion.ToString(CultureInfo.InvariantCulture)).Append(",\n");
		sb.Append("  \"kind\": \"").Append(Escape(kind)).Append("\",\n");
		sb.Append("  \"name\": \"").Append(Escape(name)).Append("\",\n");
		sb.Append("  \"savedAtUtc\": \"").Append(GetNowUtc()).Append("\",\n");
		sb.Append("  \"identity\": {\"playerId\": \"").Append(Escape(LocalPlayerId)).Append("\", \"displayName\": \"").Append(Escape(GetDisplayName())).Append("\"},\n");
		sb.Append("  \"summary\": ").Append(string.IsNullOrEmpty(summaryJson) ? "{}" : summaryJson).Append(",\n");
		sb.Append("  \"payload\": {\"encoding\": \"nrbf-base64\", \"sha256\": \"").Append(hash).Append("\", \"bytes\": ").Append(raw.Length.ToString(CultureInfo.InvariantCulture)).Append("},\n");
		sb.Append("  \"data\": \"").Append(base64).Append("\"\n");
		sb.Append("}\n");
		return BuildHeader(sb.ToString());
	}

	private static string SummaryForGame(SaveGameData data)
	{
		if (data == null)
		{
			return "{}";
		}
		string character = "";
		if (data.agentName != null && data.agentName.Length > 0 && data.agentName[0] != null)
		{
			character = data.agentName[0];
		}
		return "{\"character\": \"" + Escape(character) + "\", \"curLevel\": " + data.curLevel.ToString(CultureInfo.InvariantCulture)
			+ ", \"curLevelEndless\": " + data.curLevelEndless.ToString(CultureInfo.InvariantCulture)
			+ ", \"continues\": " + data.continues.ToString(CultureInfo.InvariantCulture)
			+ ", \"multiplayer\": " + (data.multiplayerMode ? "true" : "false")
			+ ", \"invalidate\": " + (data.invalidate ? "true" : "false")
			+ ", \"usedChunks\": " + ((data.usedChunks != null) ? data.usedChunks.Count : 0).ToString(CultureInfo.InvariantCulture) + "}";
	}

	private static string SummaryForSettings(SettingsSaveData data)
	{
		if (data == null)
		{
			return "{}";
		}
		return "{\"musicVolume\": " + data.musicVolume.ToString(CultureInfo.InvariantCulture)
			+ ", \"SFXVolume\": " + data.SFXVolume.ToString(CultureInfo.InvariantCulture)
			+ ", \"multHostPort\": \"" + Escape(data.multHostPort) + "\""
			+ ", \"multClientPort\": \"" + Escape(data.multClientPort) + "\"}";
	}

	private static string SummaryForTech(TechSettingsSaveData data)
	{
		if (data == null)
		{
			return "{}";
		}
		return "{\"currentVersion\": \"" + Escape(data.currentVersion) + "\", \"saveSlot\": " + data.saveSlot.ToString(CultureInfo.InvariantCulture) + "}";
	}

	private static string SummaryForUnlocks(UnlockSaveData data)
	{
		if (data == null)
		{
			return "{}";
		}
		int unlockCount = (data.unlocks != null) ? data.unlocks.Count : 0;
		return "{\"unlocks\": " + unlockCount.ToString(CultureInfo.InvariantCulture)
			+ ", \"totalWins\": " + data.totalWins.ToString(CultureInfo.InvariantCulture)
			+ ", \"totalGamesPlayed\": " + data.totalGamesPlayed.ToString(CultureInfo.InvariantCulture)
			+ ", \"nuggets\": " + data.nuggets.ToString(CultureInfo.InvariantCulture) + "}";
	}

	private static void WriteRecord(string kind, string name, object data, string summaryJson)
	{
		if (data == null)
		{
			Debug.Log("[OfflineSave] Skipped empty save " + kind + "/" + name);
			return;
		}
		string path = RecordPath(kind, name);
		string text = BuildRecordJson(kind, name, data, summaryJson);
		WriteAtomic(path, text);
		Debug.Log("[OfflineSave] Autosave " + kind + "/" + name + ".ssvsave (" + text.Length + " bytes) -> " + path);
	}

	private static object ReadRecordFile(string path, string expectedKind, out string error)
	{
		error = null;
		try
		{
			if (!File.Exists(path))
			{
				error = "missing";
				return null;
			}
			string text = File.ReadAllText(path, Encoding.UTF8);
			string json;
			if (!ParseHeader(text, out json))
			{
				error = "bad header/version";
				return null;
			}
			string kind = ExtractJsonString(json, "kind");
			if (!string.IsNullOrEmpty(expectedKind) && kind != expectedKind)
			{
				error = "kind mismatch: " + kind;
				return null;
			}
			string encoding = ExtractJsonString(json, "encoding");
			if (encoding != "nrbf-base64")
			{
				error = "unsupported payload encoding: " + encoding;
				return null;
			}
			string expectedHash = ExtractJsonString(json, "sha256");
			string base64 = ExtractJsonString(json, "data");
			if (string.IsNullOrEmpty(expectedHash) || string.IsNullOrEmpty(base64))
			{
				error = "missing payload";
				return null;
			}
			byte[] raw = Convert.FromBase64String(base64);
			string actualHash = Sha256Hex(raw);
			if (!string.Equals(actualHash, expectedHash, StringComparison.OrdinalIgnoreCase))
			{
				error = "payload checksum mismatch";
				return null;
			}
			object data = DeserializeNrbf(raw);
			if (data == null)
			{
				error = "empty payload";
				return null;
			}
			return data;
		}
		catch (Exception e)
		{
			error = e.GetType().Name + ": " + e.Message;
			return null;
		}
	}

	private static object LoadRecord(string kind, string name, bool backupOnly, out bool usedBackup)
	{
		usedBackup = false;
		string path = RecordPath(kind, name);
		string bak = path + ".bak";
		string error;
		if (!backupOnly)
		{
			object data = ReadRecordFile(path, kind, out error);
			if (data != null)
			{
				return data;
			}
			if (error != "missing")
			{
				Debug.Log("[OfflineSave] Main file unreadable (" + error + "), trying .bak: " + path);
			}
		}
		object backup = ReadRecordFile(bak, kind, out error);
		if (backup != null)
		{
			usedBackup = true;
			Debug.Log("[OfflineSave] Loaded backup file: " + bak);
			return backup;
		}
		if (backupOnly && error != "missing")
		{
			Debug.Log("[OfflineSave] Backup file unreadable (" + error + "): " + bak);
		}
		return null;
	}

	private static bool ExistsRecord(string kind, string name, bool backupOnly)
	{
		string path = RecordPath(kind, name);
		if (!backupOnly && File.Exists(path))
		{
			return true;
		}
		return File.Exists(path + ".bak");
	}

	private static void DeleteRecord(string kind, string name)
	{
		string path = RecordPath(kind, name);
		try
		{
			if (File.Exists(path))
			{
				File.Delete(path);
			}
			if (File.Exists(path + ".bak"))
			{
				File.Delete(path + ".bak");
			}
			if (File.Exists(path + ".tmp"))
			{
				File.Delete(path + ".tmp");
			}
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not delete " + path + ": " + e.Message);
		}
	}

	public static void SaveSave(string name, SaveGameData data)
	{
		WriteRecord("game", name, data, SummaryForGame(data));
	}

	public static SaveGameData LoadSave(string name, bool secondTry = false)
	{
		bool usedBackup;
		return LoadRecord("game", name, secondTry, out usedBackup) as SaveGameData;
	}

	public static bool ExistsSave(string name, bool secondTry = false)
	{
		return ExistsRecord("game", name, secondTry);
	}

	public static void SaveSettings(string name, SettingsSaveData data)
	{
		WriteRecord("settings", name, data, SummaryForSettings(data));
	}

	public static SettingsSaveData LoadSettings(string name, bool secondTry = false)
	{
		bool usedBackup;
		return LoadRecord("settings", name, secondTry, out usedBackup) as SettingsSaveData;
	}

	public static bool ExistsSettings(string name, bool secondTry = false)
	{
		return ExistsRecord("settings", name, secondTry);
	}

	public static void SaveTechSettings(TechSettingsSaveData data)
	{
		WriteRecord("tech", "TechSettings", data, SummaryForTech(data));
	}

	public static TechSettingsSaveData LoadTechSettings(bool secondTry = false)
	{
		bool usedBackup;
		return LoadRecord("tech", "TechSettings", secondTry, out usedBackup) as TechSettingsSaveData;
	}

	public static bool ExistsTechSettings(bool secondTry = false)
	{
		return ExistsRecord("tech", "TechSettings", secondTry);
	}

	public static void SaveUnlocks(string name, UnlockSaveData data)
	{
		WriteRecord("unlocks", name, data, SummaryForUnlocks(data));
	}

	public static UnlockSaveData LoadUnlocks(string name, bool secondTry = false)
	{
		bool usedBackup;
		return LoadRecord("unlocks", name, secondTry, out usedBackup) as UnlockSaveData;
	}

	public static bool ExistsUnlocks(string name, bool secondTry = false)
	{
		return ExistsRecord("unlocks", name, secondTry);
	}

	public static void DeleteSlot(string slotPrefix)
	{
		string p = slotPrefix ?? "";
		DeleteRecord("game", p + "SavedGame");
		DeleteRecord("game", p + "SavedGameHost");
		DeleteRecord("game", p + "SavedGameClient");
		DeleteRecord("settings", p + "GameSettings");
		DeleteRecord("unlocks", p + "GameUnlocks");
	}

	public static void DeleteGameData(string slotPrefix)
	{
		string p = slotPrefix ?? "";
		DeleteRecord("game", p + "SavedGame");
		DeleteRecord("game", p + "SavedGameHost");
		DeleteRecord("game", p + "SavedGameClient");
		DeleteRecord("unlocks", p + "GameUnlocks");
	}

	// ----- Identity -----

	private static void LoadOrCreateIdentity()
	{
		string path = Path.Combine(DataRoot, "identity.ssvsave");
		try
		{
			if (File.Exists(path))
			{
				string text = File.ReadAllText(path, Encoding.UTF8);
				string json;
				if (ParseHeader(text, out json))
				{
					playerId = ExtractJsonString(json, "playerId");
				}
			}
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not read identity file: " + e.Message);
		}
		if (string.IsNullOrEmpty(playerId))
		{
			playerId = Guid.NewGuid().ToString("D");
			WriteIdentityFile(GetDisplayName());
		}
		byte[] hash = Encoding.UTF8.GetBytes("sor-rebuild-local-identity:" + playerId);
		string hex = Sha256Hex(hash);
		ulong parsed = 0UL;
		try
		{
			parsed = ulong.Parse(hex.Substring(0, 16), NumberStyles.HexNumber, CultureInfo.InvariantCulture);
		}
		catch
		{
			parsed = 1UL;
		}
		playerIdHash = parsed != 0UL ? parsed : 1UL;
	}

	private static void WriteIdentityFile(string displayName)
	{
		try
		{
			string json = "{\n  \"format\": \"StreetsOfRogue-Rebuild-Save\",\n  \"version\": 1,\n  \"kind\": \"identity\",\n  \"playerId\": \"" + Escape(playerId)
				+ "\",\n  \"displayName\": \"" + Escape(displayName ?? "Player") + "\",\n  \"updatedAtUtc\": \"" + GetNowUtc() + "\"\n}\n";
			WriteAtomic(Path.Combine(DataRoot, "identity.ssvsave"), BuildHeader(json));
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not write identity file: " + e.Message);
		}
	}

	public static string LocalPlayerId
	{
		get
		{
			if (string.IsNullOrEmpty(playerId))
			{
				Initialize();
			}
			return playerId ?? "";
		}
	}

	public static ulong LocalPlayerIdHash
	{
		get
		{
			if (string.IsNullOrEmpty(playerId))
			{
				Initialize();
			}
			return playerIdHash;
		}
	}

	public static string GetDisplayName()
	{
		try
		{
			string path = Path.Combine(DataRoot, "identity.ssvsave");
			if (File.Exists(path))
			{
				string json;
				if (ParseHeader(File.ReadAllText(path, Encoding.UTF8), out json))
				{
					string name = ExtractJsonString(json, "displayName");
					if (!string.IsNullOrEmpty(name))
					{
						return name;
					}
				}
			}
		}
		catch
		{
		}
		return "Player";
	}

	public static void SetDisplayName(string name)
	{
		if (string.IsNullOrEmpty(name) || string.IsNullOrEmpty(playerId))
		{
			return;
		}
		WriteIdentityFile(name.Trim());
	}

	// ----- Recent P2P addresses -----

	private static void LoadAddresses()
	{
		if (addressesLoaded)
		{
			return;
		}
		addressesLoaded = true;
		try
		{
			string path = Path.Combine(DataRoot, "p2p_addresses.ssvsave");
			if (!File.Exists(path))
			{
				return;
			}
			string json;
			if (!ParseHeader(File.ReadAllText(path, Encoding.UTF8), out json))
			{
				return;
			}
			List<string> list = ExtractJsonStringArray(json, "addresses");
			recentAddresses.Clear();
			for (int i = 0; i < list.Count && recentAddresses.Count < MaxRecentAddresses; i++)
			{
				string a = (list[i] ?? "").Trim();
				if (a.Length > 0 && !recentAddresses.Contains(a))
				{
					recentAddresses.Add(a);
				}
			}
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not read P2P address history: " + e.Message);
		}
	}

	private static void SaveAddresses()
	{
		try
		{
			StringBuilder sb = new StringBuilder();
			sb.Append("{\n  \"format\": \"StreetsOfRogue-Rebuild-Save\",\n  \"version\": 1,\n  \"kind\": \"p2p_addresses\",\n  \"addresses\": [");
			for (int i = 0; i < recentAddresses.Count; i++)
			{
				if (i > 0)
				{
					sb.Append(", ");
				}
				sb.Append("\"").Append(Escape(recentAddresses[i])).Append("\"");
			}
			sb.Append("]\n}\n");
			WriteAtomic(Path.Combine(DataRoot, "p2p_addresses.ssvsave"), BuildHeader(sb.ToString()));
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not write P2P address history: " + e.Message);
		}
	}

	public static List<string> GetRecentAddresses()
	{
		LoadAddresses();
		return new List<string>(recentAddresses);
	}

	public static string GetDefaultJoinAddress(string fallback)
	{
		LoadAddresses();
		if (recentAddresses.Count > 0)
		{
			string first = recentAddresses[0];
			int sep = first.LastIndexOf(':');
			if (sep > 0)
			{
				string portText = first.Substring(sep + 1);
				if (IsValidPort(portText))
				{
					return first.Substring(0, sep);
				}
			}
			return first;
		}
		return fallback ?? "";
	}

	public static void RememberAddress(string address)
	{
		LoadAddresses();
		string value = (address ?? "").Trim();
		if (value.Length == 0)
		{
			return;
		}
		recentAddresses.Remove(value);
		recentAddresses.Insert(0, value);
		while (recentAddresses.Count > MaxRecentAddresses)
		{
			recentAddresses.RemoveAt(recentAddresses.Count - 1);
		}
		SaveAddresses();
		Debug.Log("[OfflineSave] Remembered P2P address " + value + " (history: " + recentAddresses.Count + "/" + MaxRecentAddresses + ")");
	}

	public static bool IsValidPort(string text)
	{
		int port;
		return !string.IsNullOrEmpty(text) && int.TryParse(text.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out port) && port >= 1 && port <= 65535;
	}

	// ----- Local achievements -----

	private static void LoadAchievements()
	{
		if (achievementsLoaded)
		{
			return;
		}
		achievementsLoaded = true;
		try
		{
			string path = Path.Combine(DataRoot, "achievements.ssvsave");
			if (!File.Exists(path))
			{
				return;
			}
			string json;
			if (!ParseHeader(File.ReadAllText(path, Encoding.UTF8), out json))
			{
				return;
			}
			List<string> list = ExtractJsonStringArray(json, "achievements");
			for (int i = 0; i < list.Count; i++)
			{
				if (!string.IsNullOrEmpty(list[i]))
				{
					achievements.Add(list[i]);
				}
			}
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not read local achievements: " + e.Message);
		}
	}

	private static void SaveAchievements()
	{
		try
		{
			List<string> sorted = new List<string>(achievements);
			sorted.Sort(StringComparer.Ordinal);
			StringBuilder sb = new StringBuilder();
			sb.Append("{\n  \"format\": \"StreetsOfRogue-Rebuild-Save\",\n  \"version\": 1,\n  \"kind\": \"achievements\",\n  \"updatedAtUtc\": \"").Append(GetNowUtc()).Append("\",\n  \"achievements\": [");
			for (int i = 0; i < sorted.Count; i++)
			{
				if (i > 0)
				{
					sb.Append(", ");
				}
				sb.Append("\"").Append(Escape(sorted[i])).Append("\"");
			}
			sb.Append("]\n}\n");
			WriteAtomic(Path.Combine(DataRoot, "achievements.ssvsave"), BuildHeader(sb.ToString()));
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not write local achievements: " + e.Message);
		}
	}

	public static void UnlockAchievement(string name)
	{
		if (string.IsNullOrEmpty(name))
		{
			return;
		}
		LoadAchievements();
		if (achievements.Add(name))
		{
			SaveAchievements();
			Debug.Log("[OfflineSave] Achievement stored locally: " + name);
		}
	}

	public static void ClearAchievement(string name)
	{
		if (string.IsNullOrEmpty(name))
		{
			return;
		}
		LoadAchievements();
		if (achievements.Remove(name))
		{
			SaveAchievements();
			Debug.Log("[OfflineSave] Achievement cleared locally: " + name);
		}
	}

	public static bool HasAchievement(string name)
	{
		LoadAchievements();
		return achievements.Contains(name);
	}

	// ----- Legacy content (mods) copy, read-only source -----

	private static readonly string[] LegacyContentDirs = new string[]
	{
		"CloudData/Characters",
		"CloudData/RewardConfigs",
		"CloudData/TraitConfigs",
		"CloudData/MutatorConfigs",
		"ChunkPackDownloads",
		"CampaignDownloads",
		"ChunkPacks",
		"Campaigns"
	};

	private static int CopyLegacyContent()
	{
		int copied = 0;
		if (string.IsNullOrEmpty(LegacyRoot) || !Directory.Exists(LegacyRoot))
		{
			return 0;
		}
		for (int i = 0; i < LegacyContentDirs.Length; i++)
		{
			string rel = LegacyContentDirs[i].Replace('/', Path.DirectorySeparatorChar);
			string src = Path.Combine(LegacyRoot, rel);
			string dst = Path.Combine(DataRoot, rel);
			if (!Directory.Exists(src))
			{
				continue;
			}
			copied += CopyDirIfMissing(src, dst);
		}
		return copied;
	}

	private static int CopyDirIfMissing(string srcDir, string dstDir)
	{
		int copied = 0;
		try
		{
			EnsureDir(dstDir);
			string[] files = Directory.GetFiles(srcDir);
			for (int i = 0; i < files.Length; i++)
			{
				string name = Path.GetFileName(files[i]);
				if (name.EndsWith(".meta", StringComparison.OrdinalIgnoreCase))
				{
					continue;
				}
				string target = Path.Combine(dstDir, name);
				if (!File.Exists(target))
				{
					try
					{
						File.Copy(files[i], target, false);
						copied++;
					}
					catch (Exception e)
					{
						Debug.Log("[OfflineSave] Could not copy content " + name + ": " + e.Message);
					}
				}
			}
			string[] dirs = Directory.GetDirectories(srcDir);
			for (int j = 0; j < dirs.Length; j++)
			{
				copied += CopyDirIfMissing(dirs[j], Path.Combine(dstDir, Path.GetFileName(dirs[j])));
			}
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not copy content directory " + srcDir + ": " + e.Message);
		}
		return copied;
	}

	// ----- One-time optional migration from Steam saves (read-only on source) -----

	private static readonly string[] SaveSlots = new string[] { "", "2_", "3_", "4_", "5_" };

	private static string MigrationStatePath => Path.Combine(DataRoot, "migration.ssvsave");

	private static bool HasAnyLegacySave()
	{
		if (string.IsNullOrEmpty(LegacyRoot))
		{
			return false;
		}
		for (int s = 0; s < SaveSlots.Length; s++)
		{
			string p = SaveSlots[s];
			string[] names = new string[] { p + "SavedGame.dat", p + "SavedGameHost.dat", p + "SavedGameClient.dat", p + "GameSettings.dat", p + "GameUnlocks.dat" };
			for (int i = 0; i < names.Length; i++)
			{
				if (File.Exists(Path.Combine(LegacyRoot, "CloudData", names[i])))
				{
					return true;
				}
			}
		}
		return File.Exists(Path.Combine(LegacyRoot, "TechSettings.dat"));
	}

	private static bool HasAnyRebuildSave()
	{
		string[] kinds = new string[] { "game", "settings", "tech", "unlocks" };
		for (int i = 0; i < kinds.Length; i++)
		{
			string dir = Path.Combine(DataRoot, "saves", kinds[i]);
			if (Directory.Exists(dir) && Directory.GetFiles(dir, "*.ssvsave").Length > 0)
			{
				return true;
			}
		}
		return false;
	}

	private static void WriteMigrationState(string choice)
	{
		try
		{
			string json = "{\n  \"format\": \"StreetsOfRogue-Rebuild-Save\",\n  \"version\": 1,\n  \"kind\": \"migration_state\",\n  \"choice\": \"" + Escape(choice)
				+ "\",\n  \"atUtc\": \"" + GetNowUtc() + "\"\n}\n";
			WriteAtomic(MigrationStatePath, BuildHeader(json));
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not write migration state: " + e.Message);
		}
	}

	private static bool HasMigrationState()
	{
		if (!File.Exists(MigrationStatePath))
		{
			return false;
		}
		try
		{
			string json;
			if (ParseHeader(File.ReadAllText(MigrationStatePath, Encoding.UTF8), out json))
			{
				string choice = ExtractJsonString(json, "choice");
				return !string.IsNullOrEmpty(choice);
			}
		}
		catch
		{
		}
		return true;
	}

	private static void PrepareMigrationPrompt()
	{
		MigrationPromptPending = false;
		if (HasMigrationState() || HasAnyRebuildSave() || !HasAnyLegacySave())
		{
			return;
		}
		string auto = Environment.GetEnvironmentVariable("SOR_MIGRATION_CHOICE");
		if (!string.IsNullOrEmpty(auto))
		{
			if (auto == "accept" || auto == "yes" || auto == "1")
			{
				int n = MigrateLegacySaves();
				Debug.Log("[OfflineSave] Migration accepted via environment: " + n + " file(s) copied");
				return;
			}
			if (auto == "decline" || auto == "no" || auto == "0")
			{
				DeclineLegacyMigration();
				Debug.Log("[OfflineSave] Migration declined via environment");
				return;
			}
		}
		migrationPromptOffered = true;
		MigrationPromptPending = true;
		Debug.Log("[OfflineSave] Legacy Steam save detected and no rebuild save exists: migration prompt pending");
	}

	public static int MigrateLegacySaves()
	{
		int copied = 0;
		// When the prompt was shown at boot, the game has already auto-created fresh default
		// settings/tech/unlocks in the new store. Legacy files take precedence for this one-time
		// migration (WriteAtomic keeps the fresh file as .bak).
		bool replaceFreshDefaults = migrationPromptOffered;
		migrationPromptOffered = false;
		if (string.IsNullOrEmpty(LegacyRoot))
		{
			WriteMigrationState("accepted");
			return 0;
		}
		for (int s = 0; s < SaveSlots.Length; s++)
		{
			string p = SaveSlots[s];
			copied += TryMigrate("game", p + "SavedGame", Path.Combine(LegacyRoot, "CloudData", p + "SavedGame.dat"), replaceFreshDefaults);
			copied += TryMigrate("game", p + "SavedGameHost", Path.Combine(LegacyRoot, "CloudData", p + "SavedGameHost.dat"), replaceFreshDefaults);
			copied += TryMigrate("game", p + "SavedGameClient", Path.Combine(LegacyRoot, "CloudData", p + "SavedGameClient.dat"), replaceFreshDefaults);
			copied += TryMigrate("settings", p + "GameSettings", Path.Combine(LegacyRoot, "CloudData", p + "GameSettings.dat"), replaceFreshDefaults);
			copied += TryMigrate("unlocks", p + "GameUnlocks", Path.Combine(LegacyRoot, "CloudData", p + "GameUnlocks.dat"), replaceFreshDefaults);
		}
		copied += TryMigrate("tech", "TechSettings", Path.Combine(LegacyRoot, "TechSettings.dat"), replaceFreshDefaults);
		WriteMigrationState("accepted");
		MigrationDoneThisRun = true;
		Debug.Log("[OfflineSave] Legacy migration complete: " + copied + " file(s) copied to new format (Steam save folder untouched)");
		return copied;
	}

	public static void DeclineLegacyMigration()
	{
		WriteMigrationState("declined");
		Debug.Log("[OfflineSave] Legacy migration declined; Steam save folder untouched");
	}

	private static int TryMigrate(string kind, string name, string legacyPath, bool replaceExisting)
	{
		try
		{
			if (!File.Exists(legacyPath))
			{
				return 0;
			}
			if (File.Exists(RecordPath(kind, name)) && !replaceExisting)
			{
				return 0;
			}
			object data = null;
			using (FileStream stream = new FileStream(legacyPath, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
			{
				BinaryFormatter formatter = new BinaryFormatter();
				data = formatter.Deserialize(stream);
			}
			if (kind == "game")
			{
				SaveGameData g = data as SaveGameData;
				if (g == null)
				{
					return 0;
				}
				SaveSave(name, g);
			}
			else if (kind == "settings")
			{
				SettingsSaveData s = data as SettingsSaveData;
				if (s == null)
				{
					return 0;
				}
				SaveSettings(name, s);
			}
			else if (kind == "tech")
			{
				TechSettingsSaveData t = data as TechSettingsSaveData;
				if (t == null)
				{
					return 0;
				}
				SaveTechSettings(t);
			}
			else if (kind == "unlocks")
			{
				UnlockSaveData u = data as UnlockSaveData;
				if (u == null)
				{
					return 0;
				}
				SaveUnlocks(name, u);
			}
			Debug.Log("[OfflineSave] Migrated legacy file " + legacyPath + " -> " + RecordPath(kind, name));
			return 1;
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not migrate " + legacyPath + ": " + e.Message);
			return 0;
		}
	}

	// ----- Mods/content fingerprint for the P2P handshake -----

	public static string ModsHash
	{
		get
		{
			if (string.IsNullOrEmpty(modsHash))
			{
				modsHash = ComputeModsHash();
			}
			return modsHash;
		}
	}

	private static string ComputeModsHash()
	{
		try
		{
			List<string> lines = new List<string>();
			string[] dirs = new string[]
			{
				Path.Combine(DataRoot, "CloudData", "Characters"),
				Path.Combine(DataRoot, "CloudData", "RewardConfigs"),
				Path.Combine(DataRoot, "CloudData", "TraitConfigs"),
				Path.Combine(DataRoot, "CloudData", "MutatorConfigs"),
				Path.Combine(DataRoot, "ChunkPackDownloads"),
				Path.Combine(DataRoot, "CampaignDownloads")
			};
			for (int d = 0; d < dirs.Length; d++)
			{
				if (!Directory.Exists(dirs[d]))
				{
					continue;
				}
				string[] files = Directory.GetFiles(dirs[d], "*", SearchOption.AllDirectories);
				for (int i = 0; i < files.Length; i++)
				{
					string name = Path.GetFileName(files[i]);
					if (name.EndsWith(".meta", StringComparison.OrdinalIgnoreCase) || name.EndsWith(".tmp", StringComparison.OrdinalIgnoreCase) || name.EndsWith(".bak", StringComparison.OrdinalIgnoreCase))
					{
						continue;
					}
					string rel = files[i].Substring(DataRoot.Length).TrimStart(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar).Replace('\\', '/');
					byte[] bytes = File.ReadAllBytes(files[i]);
					lines.Add(rel + ":" + bytes.Length.ToString(CultureInfo.InvariantCulture) + ":" + Sha256Hex(bytes));
				}
			}
			lines.Sort(StringComparer.Ordinal);
			string combined = string.Join("\n", lines.ToArray());
			string hash = "mods-v1:" + Sha256Hex(combined);
			Debug.Log("[OfflineSave] Mods/custom content hash: " + hash + " (" + lines.Count + " file(s))");
			return hash;
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Could not compute mods hash: " + e.Message);
			return "mods-v1:error";
		}
	}
}
