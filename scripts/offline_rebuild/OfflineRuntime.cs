using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Text;
using Mirror;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Offline / direct P2P bootstrap for the rebuilt client.
/// No Steam API is touched here:
/// - optional one-time migration prompt from the Steam save folder (read-only there),
/// - Mirror handshake (game version + mods/content hash), server rejects incompatible clients,
/// - join timeout + return to LAN menu on error,
/// - optional LAN discovery beacon (UDP broadcast, default port 27016),
/// - small OnGUI overlay with recent addresses (last 5) and detected LAN hosts.
/// </summary>
public class OfflineRuntime : MonoBehaviour, IOfflineOverlayOwner
{
	public const string Protocol = "sor-p2p-1";
	public const string DiscoveryPrefix = "SORP2P1";
	public const int DefaultPort = 27015;
	public const int DefaultDiscoveryPort = 27016;
	public const float JoinTimeoutSeconds = 12f;
	public const float HandshakeTimeoutSeconds = 8f;

	public static OfflineRuntime instance;

	// Handshake state shared with MenuGUI.CheckForLANConnect
	public static bool HandshakePending;
	public static bool HandshakeAccepted;
	public static bool HandshakeRejected;
	public static string LastError = "";

	private static bool writerReaderAssigned;

	private static readonly Dictionary<NetworkConnectionToClient, float> pendingConnections = new Dictionary<NetworkConnectionToClient, float>();
	private static readonly HashSet<NetworkConnectionToClient> acceptedConnections = new HashSet<NetworkConnectionToClient>();
	private static readonly Dictionary<string, DiscoveredHost> discoveredHosts = new Dictionary<string, DiscoveredHost>();

	private bool hostBeaconActive;
	private string hostPort = "27015";
	private float nextBeaconTime;
	private bool discoveryBroken;
	private bool updateWarningLogged;
	private OfflineOverlay runtimeOverlay;
	private UdpClient discoveryListener;
	private UdpClient discoverySender;
	private int discoveryPort = DefaultDiscoveryPort;

	private struct DiscoveredHost
	{
		public string ip;
		public string port;
		public string label;
		public float lastSeen;
	}

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
	private static void StaticBoot()
	{
		EnsureInstance();
		EnsureMirrorRegistered();
	}

	public static void EnsureInstance()
	{
		if (instance != null)
		{
			return;
		}
		GameObject existing = GameObject.Find("OfflineRuntime");
		if (existing == null)
		{
			existing = new GameObject("OfflineRuntime");
		}
		UnityEngine.Object.DontDestroyOnLoad(existing);
		OfflineRuntime runtime = existing.GetComponent<OfflineRuntime>();
		if (runtime == null)
		{
			runtime = existing.AddComponent<OfflineRuntime>();
		}
		instance = runtime;
	}

	public static void EnsureMirrorRegistered()
	{
		if (!writerReaderAssigned)
		{
			writerReaderAssigned = true;
			Mirror.Writer<P2PHandshakeHello>.write = delegate(NetworkWriter w, P2PHandshakeHello v)
			{
				w.WriteString(v.protocol ?? "");
				w.WriteString(v.version ?? "");
				w.WriteString(v.modsHash ?? "");
				w.WriteString(v.playerName ?? "");
			};
			Mirror.Reader<P2PHandshakeHello>.read = delegate(NetworkReader r)
			{
				P2PHandshakeHello h = default(P2PHandshakeHello);
				h.protocol = r.ReadString();
				h.version = r.ReadString();
				h.modsHash = r.ReadString();
				h.playerName = r.ReadString();
				return h;
			};
			Mirror.Writer<P2PHandshakeResult>.write = delegate(NetworkWriter w, P2PHandshakeResult v)
			{
				w.WriteByte(v.accepted);
				w.WriteString(v.reason ?? "");
				w.WriteString(v.hostVersion ?? "");
				w.WriteString(v.hostModsHash ?? "");
			};
			Mirror.Reader<P2PHandshakeResult>.read = delegate(NetworkReader r)
			{
				P2PHandshakeResult res = default(P2PHandshakeResult);
				res.accepted = r.ReadByte();
				res.reason = r.ReadString();
				res.hostVersion = r.ReadString();
				res.hostModsHash = r.ReadString();
				return res;
			};
		}
		// NetworkClient/NetworkServer.Shutdown() clears the handler tables, so register again here.
		NetworkClient.ReplaceHandler<P2PHandshakeResult>(HandleClientResult, requireAuthentication: false);
		NetworkServer.ReplaceHandler<P2PHandshakeHello>(HandleServerHello, requireAuthentication: false);
	}

	private static string GameVersion
	{
		get
		{
			try
			{
				GameController gc = GameController.gameController;
				if (gc != null && !string.IsNullOrEmpty(gc.version))
				{
					return gc.version;
				}
			}
			catch
			{
			}
			return Application.version ?? "unknown";
		}
	}

	private static string LocalDisplayName()
	{
		try
		{
			GameController gc = GameController.gameController;
			if (gc != null && gc.sessionDataBig != null && !string.IsNullOrEmpty(gc.sessionDataBig.multLANPlayerName))
			{
				return gc.sessionDataBig.multLANPlayerName;
			}
		}
		catch
		{
		}
		return OfflineSaveStore.GetDisplayName();
	}

	private static string ShortHash(string hash)
	{
		if (string.IsNullOrEmpty(hash))
		{
			return "";
		}
		return hash.Length > 24 ? hash.Substring(0, 24) + "..." : hash;
	}

	private static string ClipText(string value, int maxChars)
	{
		if (string.IsNullOrEmpty(value) || value.Length <= maxChars)
		{
			return value ?? "";
		}
		return value.Substring(0, Math.Max(0, maxChars - 2)) + "..";
	}

	private void Awake()
	{
		if (instance != null && instance != this)
		{
			UnityEngine.Object.Destroy(base.gameObject);
			return;
		}
		instance = this;
		UnityEngine.Object.DontDestroyOnLoad(base.gameObject);
		try
		{
			GameObject overlayGo = new GameObject("OfflineRuntimeOverlay");
			UnityEngine.Object.DontDestroyOnLoad(overlayGo);
			runtimeOverlay = overlayGo.AddComponent<OfflineOverlay>();
			runtimeOverlay.owner = this;
			runtimeOverlay.enabled = false;
		}
		catch (Exception e)
		{
			Debug.Log("[Offline] Overlay init failed: " + e.Message);
		}
		EnsureMirrorRegistered();
		try
		{
			OfflineSaveStore.Initialize();
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineSave] Initialize failed: " + e.Message);
		}
		try
		{
			OfflineOptions.Ensure();
		}
		catch (Exception e)
		{
			Debug.Log("[OfflineOptions] Initialize failed: " + e.Message);
		}
		SetupDiscovery();
	}

	// ----- Hooks called from MenuGUI / NetworkManagerUWP -----

	public static void NotifyHostStarting(string port)
	{
		EnsureMirrorRegistered();
		EnsureInstance();
		HandshakePending = false;
		HandshakeAccepted = false;
		HandshakeRejected = false;
		LastError = "";
		pendingConnections.Clear();
		acceptedConnections.Clear();
		try
		{
			if (GameController.gameController != null && GameController.gameController.networkManagerUWP != null)
			{
				GameController.gameController.networkManagerUWP.holdServerConnectUntilReleased = true;
			}
		}
		catch (Exception e)
		{
			Debug.Log("[P2P] Could not set server connect hold: " + e.Message);
		}
		if (instance != null)
		{
			instance.hostPort = OfflineSaveStore.IsValidPort(port) ? port.Trim() : DefaultPort.ToString(CultureInfo.InvariantCulture);
			instance.hostBeaconActive = true;
			instance.nextBeaconTime = 0f;
		}
		string name = LocalDisplayName();
		if (!string.IsNullOrEmpty(name))
		{
			OfflineSaveStore.SetDisplayName(name);
		}
		Debug.Log("[P2P] Host ready: UDP port " + (instance != null ? instance.hostPort : port) + ", version=" + GameVersion + ", mods=" + OfflineSaveStore.ModsHash);
	}

	public static void NotifyClientJoining(string address, string port)
	{
		EnsureMirrorRegistered();
		EnsureInstance();
		HandshakePending = false;
		HandshakeAccepted = false;
		HandshakeRejected = false;
		LastError = "";
		try
		{
			if (GameController.gameController != null && GameController.gameController.networkManagerUWP != null)
			{
				GameController.gameController.networkManagerUWP.holdClientScene = true;
			}
		}
		catch (Exception e)
		{
			Debug.Log("[P2P] Could not set client scene hold: " + e.Message);
		}
		if (instance != null)
		{
			instance.hostBeaconActive = false;
		}
		string endpoint = (address ?? "").Trim() + ":" + (port ?? "").Trim();
		OfflineSaveStore.RememberAddress(endpoint);
		string name = LocalDisplayName();
		if (!string.IsNullOrEmpty(name))
		{
			OfflineSaveStore.SetDisplayName(name);
		}
		Debug.Log("[P2P] Joining host at " + endpoint + " (version=" + GameVersion + ", mods=" + OfflineSaveStore.ModsHash + ")");
	}

	public static void NotifyCancelled()
	{
		HandshakePending = false;
		HandshakeAccepted = false;
		HandshakeRejected = false;
		LastError = "";
		pendingConnections.Clear();
		acceptedConnections.Clear();
		try
		{
			if (GameController.gameController != null && GameController.gameController.networkManagerUWP != null)
			{
				GameController.gameController.networkManagerUWP.holdClientScene = false;
			}
		}
		catch
		{
		}
		if (instance != null)
		{
			instance.hostBeaconActive = false;
		}
		Debug.Log("[P2P] Connection attempt cancelled");
	}

	public static void NotifyServerStopped()
	{
		pendingConnections.Clear();
		acceptedConnections.Clear();
		if (instance != null)
		{
			instance.hostBeaconActive = false;
		}
	}

	public static void NotifyServerConnect(NetworkConnectionToClient conn)
	{
		if (conn == null)
		{
			return;
		}
		EnsureMirrorRegistered();
		if (NetworkServer.localConnection != null && conn == NetworkServer.localConnection)
		{
			return;
		}
		if (acceptedConnections.Contains(conn))
		{
			return;
		}
		pendingConnections[conn] = Time.realtimeSinceStartup;
		Debug.Log("[P2P] Incoming connection from " + conn.address + ": waiting for version/mods handshake");
	}

	public static void NotifyClientConnect()
	{
		if (NetworkServer.active)
		{
			return;
		}
		EnsureMirrorRegistered();
		HandshakePending = true;
		HandshakeAccepted = false;
		HandshakeRejected = false;
		LastError = "";
		P2PHandshakeHello hello = default(P2PHandshakeHello);
		hello.protocol = Protocol;
		hello.version = GameVersion;
		hello.modsHash = OfflineSaveStore.ModsHash;
		hello.playerName = LocalDisplayName();
		NetworkClient.Send(hello);
		Debug.Log("[P2P] Client connected to host; handshake hello sent (version=" + hello.version + ", mods=" + hello.modsHash + ")");
	}

	// ----- Mirror handshake handlers -----

	private static void HandleServerHello(NetworkConnectionToClient conn, P2PHandshakeHello hello)
	{
		if (conn == null)
		{
			return;
		}
		pendingConnections.Remove(conn);
		string localVersion = GameVersion;
		string localMods = OfflineSaveStore.ModsHash;
		string reason = "";
		if (hello.protocol != Protocol)
		{
			reason = "protocole incompatible";
		}
		if (hello.version != localVersion)
		{
			reason = JoinReasons(reason, "version du jeu incompatible (hote=" + localVersion + ", client=" + hello.version + ")");
		}
		if (hello.modsHash != localMods)
		{
			reason = JoinReasons(reason, "liste de mods differente (hote=" + ShortHash(localMods) + ", client=" + ShortHash(hello.modsHash) + ")");
		}
		P2PHandshakeResult result = default(P2PHandshakeResult);
		result.hostVersion = localVersion;
		result.hostModsHash = localMods;
		if (reason.Length == 0)
		{
			result.accepted = 1;
			result.reason = "OK";
			acceptedConnections.Add(conn);
			Debug.Log("[P2P] Handshake accepted: " + (string.IsNullOrEmpty(hello.playerName) ? "client" : hello.playerName) + " from " + conn.address + " (version=" + hello.version + ")");
			conn.Send(result);
			try
			{
				if (GameController.gameController != null && GameController.gameController.networkManagerUWP != null)
				{
					GameController.gameController.networkManagerUWP.ReleaseHeldServerConnection(conn);
				}
			}
			catch (Exception e)
			{
				Debug.Log("[P2P] Could not release held server connection: " + e.Message);
			}
		}
		else
		{
			result.accepted = 0;
			result.reason = reason;
			Debug.Log("[P2P] Handshake rejected from " + conn.address + ": " + reason);
			conn.Send(result);
			if (instance != null)
			{
				instance.StartCoroutine(instance.RejectAfterDelay(conn));
			}
		}
	}

	private static string JoinReasons(string current, string next)
	{
		if (string.IsNullOrEmpty(current))
		{
			return next;
		}
		return current + "; " + next;
	}

	private IEnumerator RejectAfterDelay(NetworkConnectionToClient conn)
	{
		// Give the result message a moment to reach the client before closing the connection.
		yield return null;
		yield return new WaitForSecondsRealtime(0.4f);
		try
		{
			if (conn != null)
			{
				conn.Disconnect();
			}
		}
		catch (Exception e)
		{
			Debug.Log("[P2P] Reject disconnect skipped: " + e.Message);
		}
	}

	private static void HandleClientResult(P2PHandshakeResult result)
	{
		HandshakePending = false;
		HandshakeAccepted = result.accepted != 0;
		HandshakeRejected = !HandshakeAccepted;
		LastError = result.reason ?? "";
		Debug.Log("[P2P] Handshake result: accepted=" + HandshakeAccepted + ", reason=" + LastError + ", hostVersion=" + result.hostVersion + ", hostMods=" + ShortHash(result.hostModsHash));
		if (!HandshakeAccepted)
		{
			string message = "Connexion refusee par l'hote: " + LastError;
			OfflineSaveStore.SetStatus(message, 10f);
		}
	}

	/// <summary>
	/// Stops a failed join attempt and returns to the LAN menu with a clear message.
	/// </summary>
	public static void CleanupFailedJoin(string reason)
	{
		string message = "Connexion impossible: " + reason;
		OfflineSaveStore.SetStatus(message, 10f);
		LastError = reason ?? "";
		Debug.Log("[P2P] Join failed -> " + message);
		HandshakePending = false;
		HandshakeAccepted = false;
		HandshakeRejected = false;
		try
		{
			GameController gc = GameController.gameController;
			if (gc != null)
			{
				if (gc.menuGUI != null)
				{
					try
					{
						gc.menuGUI.CloseConnecting();
					}
					catch
					{
					}
				}
				try
				{
					if (gc.networkManagerB != null)
					{
						gc.networkManagerB.StopClient();
					}
				}
				catch
				{
				}
				try
				{
					if (gc.networkManagerUWP != null)
					{
						NetworkClient.Shutdown();
						gc.networkManagerB.DestroyNetworkManager(managerIsHost: false);
					}
				}
				catch
				{
				}
				gc.networkManagerUWP = null;
				gc.networkManagerB = null;
				if (gc.menuGUI != null && gc.menuGUI.titleScreen)
				{
					try
					{
						gc.menuGUI.OpenMultiplayerLAN();
					}
					catch (Exception e)
					{
						Debug.Log("[P2P] Could not reopen LAN menu: " + e.Message);
					}
				}
				// Keep the failure reason visible (OpenMultiplayerLAN sets a default status hint).
				OfflineSaveStore.SetStatus(message, 10f);
			}
		}
		catch (Exception e)
		{
			Debug.Log("[P2P] Cleanup error: " + e.Message);
		}
	}

	// ----- Update loop: timeouts, beacon, discovery -----

	private void Update()
	{
		try
		{
			if (runtimeOverlay != null)
			{
				bool needOverlay = OfflineSaveStore.MigrationPromptPending || Time.realtimeSinceStartup < OfflineSaveStore.StatusMessageUntil;
				if (!needOverlay)
				{
					GameController g = GameController.gameController;
					needOverlay = g != null && g.menuGUI != null && g.menuGUI.titleScreen && g.menuGUI.multiplayerLAN != null && g.menuGUI.multiplayerLAN.activeSelf;
				}
				if (runtimeOverlay.enabled != needOverlay)
				{
					runtimeOverlay.enabled = needOverlay;
				}
			}
			if (pendingConnections.Count > 0)
			{
				List<NetworkConnectionToClient> keys = new List<NetworkConnectionToClient>(pendingConnections.Keys);
				for (int i = 0; i < keys.Count; i++)
				{
					NetworkConnectionToClient c = keys[i];
					float started;
					if (c == null || !pendingConnections.TryGetValue(c, out started))
					{
						pendingConnections.Remove(c);
						continue;
					}
					if (Time.realtimeSinceStartup - started > 6f)
					{
						pendingConnections.Remove(c);
						Debug.Log("[P2P] Handshake timeout for incoming connection " + c.address + ": disconnecting");
						try
						{
							c.Disconnect();
						}
						catch
						{
						}
					}
				}
			}
			if (hostBeaconActive && NetworkServer.active && Time.unscaledTime >= nextBeaconTime)
			{
				nextBeaconTime = Time.unscaledTime + 1f;
				SendBeacon();
			}
			if (hostBeaconActive && !NetworkServer.active && !NetworkClient.active)
			{
				hostBeaconActive = false;
			}
			UpdateDiscovery();
		}
		catch (Exception e)
		{
			if (!updateWarningLogged)
			{
				updateWarningLogged = true;
				Debug.LogWarning("[P2P] Update error: " + e.Message);
			}
		}
	}

	// ----- Optional LAN discovery (UDP broadcast) -----

	private void SetupDiscovery()
	{
		string disabled = Environment.GetEnvironmentVariable("SOR_P2P_DISCOVERY");
		if (disabled == "0" || disabled == "false")
		{
			Debug.Log("[P2P] LAN discovery disabled by SOR_P2P_DISCOVERY=0");
			return;
		}
		string portEnv = Environment.GetEnvironmentVariable("SOR_P2P_DISCOVERY_PORT");
		int parsedPort;
		if (!string.IsNullOrEmpty(portEnv) && int.TryParse(portEnv, NumberStyles.Integer, CultureInfo.InvariantCulture, out parsedPort) && parsedPort >= 1 && parsedPort <= 65535)
		{
			discoveryPort = parsedPort;
		}
		try
		{
			discoveryListener = new UdpClient();
			discoveryListener.Client.SetSocketOption(SocketOptionLevel.Socket, SocketOptionName.ReuseAddress, true);
			discoveryListener.Client.Bind(new IPEndPoint(IPAddress.Any, discoveryPort));
			discoveryListener.EnableBroadcast = true;
			discoverySender = new UdpClient();
			discoverySender.EnableBroadcast = true;
			Debug.Log("[P2P] LAN discovery ready on UDP broadcast port " + discoveryPort);
		}
		catch (Exception e)
		{
			discoveryBroken = true;
			discoveryListener = null;
			discoverySender = null;
			Debug.Log("[P2P] LAN discovery unavailable (manual IP join still works): " + e.Message);
		}
	}

	private void SendBeacon()
	{
		if (discoveryBroken || discoverySender == null)
		{
			return;
		}
		try
		{
			string name = LocalDisplayName().Replace("|", " ");
			string payload = DiscoveryPrefix + "|" + hostPort + "|" + GameVersion + "|" + OfflineSaveStore.ModsHash + "|" + name;
			byte[] bytes = Encoding.UTF8.GetBytes(payload);
			discoverySender.Send(bytes, bytes.Length, new IPEndPoint(IPAddress.Broadcast, discoveryPort));
			try
			{
				discoverySender.Send(bytes, bytes.Length, new IPEndPoint(IPAddress.Loopback, discoveryPort));
			}
			catch
			{
			}
		}
		catch (Exception e)
		{
			discoveryBroken = true;
			Debug.Log("[P2P] LAN beacon failed (manual IP join still works): " + e.Message);
		}
	}

	private void UpdateDiscovery()
	{
		if (discoveryBroken || discoveryListener == null)
		{
			return;
		}
		int guard = 0;
		while (discoveryListener.Available > 0 && guard < 20)
		{
			guard++;
			try
			{
				IPEndPoint remote = new IPEndPoint(IPAddress.Any, 0);
				byte[] bytes = discoveryListener.Receive(ref remote);
				string text = Encoding.UTF8.GetString(bytes);
				string[] parts = text.Split('|');
				if (parts.Length < 5 || parts[0] != DiscoveryPrefix)
				{
					continue;
				}
				string port = parts[1];
				string version = parts[2];
				string mods = parts[3];
				string name = parts[4];
				bool compatible = version == GameVersion && mods == OfflineSaveStore.ModsHash;
				string key = remote.Address.ToString() + ":" + port;
				DiscoveredHost host;
				host.ip = remote.Address.ToString();
				host.port = port;
				host.label = (string.IsNullOrEmpty(name) ? "Hote" : name) + " - " + version + (compatible ? "" : " (incompatible)");
				host.lastSeen = Time.unscaledTime;
				bool isNew = !discoveredHosts.ContainsKey(key);
				discoveredHosts[key] = host;
				if (isNew)
				{
					Debug.Log("[P2P] LAN discovery found host " + host.ip + ":" + host.port + " (" + host.label + ", compatible=" + compatible + ")");
				}
			}
			catch (Exception e)
			{
				discoveryBroken = true;
				Debug.Log("[P2P] LAN discovery listener stopped: " + e.Message);
				break;
			}
		}
		if (discoveredHosts.Count > 0)
		{
			List<string> stale = new List<string>();
			foreach (KeyValuePair<string, DiscoveredHost> kv in discoveredHosts)
			{
				if (Time.unscaledTime - kv.Value.lastSeen > 10f)
				{
					stale.Add(kv.Key);
				}
			}
			for (int i = 0; i < stale.Count; i++)
			{
				discoveredHosts.Remove(stale[i]);
			}
		}
	}

	// ----- OnGUI overlay: migration prompt, status, recent addresses, LAN hosts -----

	private static void FillJoinFields(string ip, string port)
	{
		try
		{
			GameObject addr = GameObject.Find("LANClientAddressField");
			if (addr != null)
			{
				addr.GetComponent<InputField>().text = ip ?? "";
			}
			if (!string.IsNullOrEmpty(port))
			{
				GameObject p = GameObject.Find("LANClientPortField");
				if (p != null)
				{
					p.GetComponent<InputField>().text = port;
				}
			}
			Debug.Log("[P2P] Join fields filled: " + (ip ?? "") + ":" + (port ?? ""));
		}
		catch (Exception e)
		{
			Debug.Log("[P2P] Could not fill join fields: " + e.Message);
		}
	}

	public void DrawOverlayGUI()
	{
		try
		{
			if (OfflineSaveStore.MigrationPromptPending)
			{
				DrawMigrationPrompt();
			}
			DrawStatus();
			DrawLanPanel();
		}
		catch (Exception e)
		{
			if (!updateWarningLogged)
			{
				updateWarningLogged = true;
				Debug.LogWarning("[Offline] OnGUI error: " + e.Message);
			}
		}
	}

	private void DrawMigrationPrompt()
	{
		float w = 620f;
		float h = 250f;
		float x = (Screen.width - w) * 0.5f;
		float y = Mathf.Max(10f, Screen.height - h - 24f);
		GUI.Box(new Rect(x, y, w, h), "Streets of Rogue - sauvegarde locale (.ssvsave)");
		GUI.Label(new Rect(x + 20f, y + 38f, w - 40f, 24f), "Sauvegarde Steam detectee dans le dossier d'origine (lecture seule).");
		GUI.Label(new Rect(x + 20f, y + 64f, w - 40f, 72f), "Copier cette sauvegarde vers le nouveau format local ?\nL'original Steam ne sera jamais modifie. Vous pouvez aussi repondre Non et recommencer une partie.");
		GUI.Label(new Rect(x + 20f, y + 140f, w - 40f, 22f), "Dossier local : " + OfflineSaveStore.DataRoot);
		if (GUI.Button(new Rect(x + 60f, y + 178f, 220f, 46f), "Oui, copier ma sauvegarde"))
		{
			OfflineSaveStore.MigrationPromptPending = false;
			int count = OfflineSaveStore.MigrateLegacySaves();
			OfflineSaveStore.SetStatus("Migration terminee: " + count + " fichier(s) copie(s) vers .ssvsave", 8f);
			try
			{
				if (GameController.gameController != null)
				{
					GameController.gameController.saveLoad.LoadSettings(false);
					if (GameController.gameController.unlocks != null)
					{
						GameController.gameController.unlocks.LoadUnlockData(false);
					}
				}
			}
			catch (Exception e)
			{
				Debug.Log("[OfflineSave] Reload settings/unlocks after migration skipped: " + e.Message);
			}
		}
		if (GUI.Button(new Rect(x + 340f, y + 178f, 220f, 46f), "Non, plus tard"))
		{
			OfflineSaveStore.MigrationPromptPending = false;
			OfflineSaveStore.DeclineLegacyMigration();
			OfflineSaveStore.SetStatus("Migration refusee: le jeu utilisera une nouvelle sauvegarde locale", 6f);
		}
	}

	private void DrawStatus()
	{
		if (Time.realtimeSinceStartup >= OfflineSaveStore.StatusMessageUntil)
		{
			return;
		}
		string msg = OfflineSaveStore.StatusMessage;
		if (string.IsNullOrEmpty(msg))
		{
			return;
		}
		float w = Mathf.Min(Screen.width - 40f, 760f);
		float h = string.IsNullOrEmpty(LastError) || !msg.Contains("refusee") && !msg.Contains("impossible") ? 62f : 90f;
		float x = (Screen.width - w) * 0.5f;
		float y = 14f;
		GUI.Box(new Rect(x, y, w, h), "P2P / Sauvegarde locale");
		GUI.Label(new Rect(x + 14f, y + 26f, w - 28f, h - 30f), msg);
	}

	private void DrawLanPanel()
	{
		GameController gc = GameController.gameController;
		if (gc == null || gc.menuGUI == null || !gc.menuGUI.titleScreen)
		{
			return;
		}
		GameObject lan = gc.menuGUI.multiplayerLAN;
		if (lan == null || !lan.activeSelf)
		{
			return;
		}
		// Keep the overlay inside the left margin so it never covers the LAN panel (starts near x=205 at 1280 px).
		float w = 188f;
		float x = 8f;
		float y = 112f;
		List<string> recent = OfflineSaveStore.GetRecentAddresses();
		List<DiscoveredHost> hosts = new List<DiscoveredHost>();
		foreach (KeyValuePair<string, DiscoveredHost> kv in discoveredHosts)
		{
			if (hosts.Count >= 4)
			{
				break;
			}
			hosts.Add(kv.Value);
		}
		string last = LastError ?? "";
		string refusalLine = "";
		if (last.Length > 0)
		{
			if (last.IndexOf("mods", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				refusalLine = "Refus: mods";
			}
			else if (last.IndexOf("version", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				refusalLine = "Refus: version";
			}
			else if (last.IndexOf("delai", StringComparison.OrdinalIgnoreCase) >= 0 || last.IndexOf("timeout", StringComparison.OrdinalIgnoreCase) >= 0)
			{
				refusalLine = "Echec: delai";
			}
			else
			{
				refusalLine = "Echec: voir haut";
			}
		}
		float h = 26f + 22f + (recent.Count == 0 ? 22f : recent.Count * 26f) + 8f + 22f + (hosts.Count == 0 ? 22f : hosts.Count * 26f) + 8f + 100f + (refusalLine.Length > 0 ? 20f : 0f) + 10f;
		Rect panel = new Rect(x, y, w, h);
		Color oldColor = GUI.color;
		GUI.color = new Color(0.04f, 0.04f, 0.09f, 0.97f);
		GUI.DrawTexture(panel, Texture2D.whiteTexture);
		GUI.color = oldColor;
		GUI.Box(panel, "P2P - 27015");
		float cy = y + 26f;

		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "Adresses (5 max):");
		cy += 22f;
		if (recent.Count == 0)
		{
			GUI.Label(new Rect(x + 14f, cy, w - 28f, 20f), "(aucune)");
			cy += 22f;
		}
		else
		{
			for (int i = 0; i < recent.Count; i++)
			{
				string entry = recent[i];
				if (GUI.Button(new Rect(x + 10f, cy, w - 20f, 24f), ClipText(entry, 21)))
				{
					string ip = entry;
					string port = null;
					int sep = entry.LastIndexOf(':');
					if (sep > 0)
					{
						ip = entry.Substring(0, sep);
						port = entry.Substring(sep + 1);
					}
					FillJoinFields(ip, port);
				}
				cy += 26f;
			}
		}

		cy += 8f;
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "Hotes LAN :");
		cy += 22f;
		if (hosts.Count == 0)
		{
			GUI.Label(new Rect(x + 14f, cy, w - 28f, 20f), "(aucun)");
			cy += 22f;
		}
		else
		{
			for (int i = 0; i < hosts.Count; i++)
			{
				DiscoveredHost host = hosts[i];
				string hostText = host.ip + ":" + host.port;
				if (!string.IsNullOrEmpty(host.label) && host.label.IndexOf("incompatible", StringComparison.OrdinalIgnoreCase) >= 0)
				{
					hostText += " !";
				}
				if (GUI.Button(new Rect(x + 10f, cy, w - 20f, 24f), ClipText(hostText, 21)))
				{
					FillJoinFields(host.ip, host.port);
				}
				cy += 26f;
			}
		}

		cy += 8f;
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "HEBERGER: panneau");
		cy += 20f;
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "REJOINDRE: IP+port");
		cy += 20f;
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "Distant: Tailscale");
		cy += 20f;
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "Version: " + GameVersion);
		cy += 20f;
		string modsShort = OfflineSaveStore.ModsHash ?? "";
		int modsSep = modsShort.IndexOf(':');
		if (modsSep >= 0)
		{
			modsShort = modsShort.Substring(modsSep + 1);
		}
		GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), "Mods: " + ClipText(modsShort, 12));
		cy += 20f;
		if (refusalLine.Length > 0)
		{
			GUI.Label(new Rect(x + 10f, cy, w - 20f, 20f), refusalLine);
		}
	}
}

public struct P2PHandshakeHello : NetworkMessage
{
	public string protocol;
	public string version;
	public string modsHash;
	public string playerName;
}

public struct P2PHandshakeResult : NetworkMessage
{
	public byte accepted;
	public string reason;
	public string hostVersion;
	public string hostModsHash;
}

