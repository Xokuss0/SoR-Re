using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class UnityBuildPlatform
{
    private const string Marker = "[SOR-BUILD-PLATFORM]";
    private const string AndroidPackage = "com.streetsofrogue.offline";
    private const string IosBundleId = "com.streetsofrogue.offline";

    [Serializable]
    public class PlatformBuildInfo
    {
        public string status;
        public string generated_at_utc;
        public string unity_version;
        public string target_id;
        public string build_target;
        public string build_target_group;
        public string output_path;
        public string build_result;
        public int total_errors;
        public int total_warnings;
        public long total_size_bytes;
        public double total_time_sec;
        public string[] scenes;
        public int scene_count;
        public int scripting_backend;
        public string scripting_backend_name;
        public int api_compatibility_level;
        public string application_identifier;
        public string bundle_version;
        public int android_bundle_version_code;
        public string android_target_architectures;
        public string company_name;
        public string product_name;
        public string output_exists;
        public bool output_is_file;
        public bool output_is_directory;
        public long output_bytes;
        public string data_directory;
        public bool data_directory_exists;
        public string managed_assembly_path;
        public bool managed_assembly_exists;
        public long managed_assembly_bytes;
        public string managed_assembly_sha256;
        public string character_pack_path;
        public bool character_pack_exists;
        public string[] steps;
        public string[] errors;
        public string exception;
    }

    private static string ArgValue(string[] args, string name)
    {
        for (int i = 0; i < args.Length - 1; i++)
        {
            if (args[i] == name)
            {
                return args[i + 1];
            }
        }
        return null;
    }

    private static string Sha256File(string path)
    {
        using (SHA256 sha = SHA256.Create())
        using (FileStream fs = File.OpenRead(path))
        {
            byte[] hash = sha.ComputeHash(fs);
            return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        }
    }

    private static bool IsWindows(string id) { return id == "windows"; }
    private static bool IsMac(string id) { return id == "macos"; }
    private static bool IsAndroid(string id) { return id == "android"; }
    private static bool IsIos(string id) { return id == "ios"; }

    private static void ConfigureTarget(string id, List<string> errors)
    {
        if (IsAndroid(id))
        {
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Android, AndroidPackage);
            PlayerSettings.Android.bundleVersionCode = 1;
            PlayerSettings.Android.targetArchitectures = AndroidArchitecture.ARM64;
            PlayerSettings.SetScriptingBackend(BuildTargetGroup.Android, ScriptingImplementation.IL2CPP);
            PlayerSettings.bundleVersion = "1.0";
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.allowedAutorotateToPortrait = false;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            EditorUserBuildSettings.buildAppBundle = false;
            EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
        }
        else if (IsIos(id))
        {
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.iOS, IosBundleId);
            PlayerSettings.iOS.targetDevice = iOSTargetDevice.iPhoneAndiPad;
            PlayerSettings.iOS.sdkVersion = iOSSdkVersion.DeviceSDK;
            PlayerSettings.iOS.appleEnableAutomaticSigning = false;
            PlayerSettings.iOS.appleDeveloperTeamID = "";
            PlayerSettings.SetScriptingBackend(BuildTargetGroup.iOS, ScriptingImplementation.IL2CPP);
            PlayerSettings.bundleVersion = "1.0";
            PlayerSettings.defaultInterfaceOrientation = UIOrientation.LandscapeLeft;
            PlayerSettings.allowedAutorotateToPortrait = false;
            PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;
            PlayerSettings.allowedAutorotateToLandscapeLeft = true;
            PlayerSettings.allowedAutorotateToLandscapeRight = true;
            EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.iOS, BuildTarget.iOS);
        }
        else if (IsWindows(id) || IsMac(id))
        {
            PlayerSettings.SetScriptingBackend(BuildTargetGroup.Standalone, ScriptingImplementation.Mono2x);
            PlayerSettings.SetApplicationIdentifier(BuildTargetGroup.Standalone, AndroidPackage);
        }
        else
        {
            errors.Add("unsupported platform id: " + id);
        }
    }

    public static void Build()
    {
        string[] args = Environment.GetCommandLineArgs();
        string targetId = ArgValue(args, "-sorBuildTarget");
        if (string.IsNullOrEmpty(targetId))
        {
            targetId = "windows";
        }
        targetId = targetId.ToLowerInvariant();
        string buildPath = ArgValue(args, "-sorBuildPath");
        string reportPath = ArgValue(args, "-sorReport");
        string projectRoot = Path.GetDirectoryName(Application.dataPath);
        if (string.IsNullOrEmpty(buildPath))
        {
            buildPath = Path.Combine(projectRoot, "..", targetId + "-build", "StreetsOfRogue");
        }
        buildPath = Path.GetFullPath(buildPath);
        if (string.IsNullOrEmpty(reportPath))
        {
            reportPath = Path.Combine(projectRoot, "unity-" + targetId + "-build.json");
        }
        reportPath = Path.GetFullPath(reportPath);

        BuildTarget target = BuildTarget.StandaloneWindows64;
        BuildTargetGroup group = BuildTargetGroup.Standalone;
        BuildOptions buildOptions = BuildOptions.CompressWithLz4HC;
        if (IsWindows(targetId))
        {
            target = BuildTarget.StandaloneWindows64;
            group = BuildTargetGroup.Standalone;
        }
        else if (IsMac(targetId))
        {
            target = BuildTarget.StandaloneOSX;
            group = BuildTargetGroup.Standalone;
        }
        else if (IsAndroid(targetId))
        {
            target = BuildTarget.Android;
            group = BuildTargetGroup.Android;
            buildOptions = BuildOptions.None;
        }
        else if (IsIos(targetId))
        {
            target = BuildTarget.iOS;
            group = BuildTargetGroup.iOS;
            buildOptions = BuildOptions.None;
        }

        PlatformBuildInfo info = new PlatformBuildInfo();
        info.generated_at_utc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        info.unity_version = Application.unityVersion;
        info.target_id = targetId;
        info.build_target = target.ToString();
        info.build_target_group = group.ToString();
        info.output_path = buildPath;
        info.company_name = PlayerSettings.companyName;
        info.product_name = PlayerSettings.productName;
        info.errors = new string[0];
        info.steps = new string[0];

        List<string> errors = new List<string>();
        ConfigureTarget(targetId, errors);
        info.scripting_backend = (int)PlayerSettings.GetScriptingBackend(group);
        info.scripting_backend_name = PlayerSettings.GetScriptingBackend(group).ToString();
        info.api_compatibility_level = (int)PlayerSettings.GetApiCompatibilityLevel(group);
        info.application_identifier = PlayerSettings.GetApplicationIdentifier(group);
        info.bundle_version = PlayerSettings.bundleVersion;
        if (IsAndroid(targetId))
        {
            info.android_bundle_version_code = PlayerSettings.Android.bundleVersionCode;
            info.android_target_architectures = PlayerSettings.Android.targetArchitectures.ToString();
        }

        BuildReport report = null;
        try
        {
            string[] scenes = EditorBuildSettings.scenes
                .Where(s => s.enabled && !string.IsNullOrEmpty(s.path))
                .Select(s => s.path)
                .ToArray();
            info.scenes = scenes;
            info.scene_count = scenes.Length;
            if (scenes.Length == 0)
            {
                errors.Add("no enabled scenes in EditorBuildSettings");
            }
            if (errors.Count == 0)
            {
                string parent = Path.GetDirectoryName(buildPath);
                if (!string.IsNullOrEmpty(parent))
                {
                    Directory.CreateDirectory(parent);
                }
                BuildPlayerOptions options = new BuildPlayerOptions();
                options.scenes = scenes;
                options.locationPathName = buildPath;
                options.target = target;
                options.targetGroup = group;
                options.options = buildOptions;
                report = BuildPipeline.BuildPlayer(options);
            }
        }
        catch (Exception e)
        {
            info.exception = e.GetType().Name + ": " + e.Message + "\n" + e.StackTrace;
            errors.Add("build exception: " + e.GetType().Name + ": " + e.Message);
        }

        if (report != null)
        {
            BuildSummary summary = report.summary;
            info.build_result = summary.result.ToString();
            info.total_errors = (int)summary.totalErrors;
            info.total_warnings = (int)summary.totalWarnings;
            info.total_size_bytes = (long)summary.totalSize;
            info.total_time_sec = Math.Round(summary.totalTime.TotalSeconds, 3);
            info.output_path = summary.outputPath;
            List<string> steps = new List<string>();
            if (report.steps != null)
            {
                foreach (BuildStep step in report.steps)
                {
                    steps.Add("depth=" + step.depth + " duration_sec=" + Math.Round(step.duration.TotalSeconds, 3) + " " + step.name);
                }
            }
            info.steps = steps.ToArray();
            if (summary.result != BuildResult.Succeeded)
            {
                errors.Add("BuildPipeline.BuildPlayer result: " + summary.result + " errors=" + summary.totalErrors);
            }
        }
        else if (errors.Count == 0)
        {
            errors.Add("BuildPipeline.BuildPlayer returned no report");
        }

        string output = string.IsNullOrEmpty(info.output_path) ? buildPath : info.output_path;
        info.output_is_file = File.Exists(output);
        info.output_is_directory = Directory.Exists(output);
        info.output_exists = (info.output_is_file || info.output_is_directory).ToString();
        if (info.output_is_file)
        {
            info.output_bytes = new FileInfo(output).Length;
        }
        if (IsMac(targetId))
        {
            string[] candidates = new string[]
            {
                Path.Combine(output, "Contents", "Resources", "Data"),
                Path.Combine(output, "Contents", "Data")
            };
            info.data_directory = candidates[0];
            for (int i = 0; i < candidates.Length; i++)
            {
                if (Directory.Exists(candidates[i]))
                {
                    info.data_directory = candidates[i];
                    break;
                }
            }
            info.data_directory_exists = Directory.Exists(info.data_directory);
        }
        else if (IsIos(targetId))
        {
            info.data_directory = Path.Combine(output, "Data");
            info.data_directory_exists = Directory.Exists(info.data_directory);
        }
        else if (IsAndroid(targetId))
        {
            info.data_directory = "";
            info.data_directory_exists = false;
        }
        else
        {
            string dataOutput = output;
            if (IsWindows(targetId) && dataOutput.EndsWith(".exe", StringComparison.OrdinalIgnoreCase))
            {
                dataOutput = dataOutput.Substring(0, dataOutput.Length - 4);
            }
            else if (targetId == "linux" && dataOutput.EndsWith(".x86_64", StringComparison.OrdinalIgnoreCase))
            {
                dataOutput = dataOutput.Substring(0, dataOutput.Length - 7);
            }
            info.data_directory = dataOutput + "_Data";
            info.data_directory_exists = Directory.Exists(info.data_directory);
        }

        if (info.data_directory_exists)
        {
            info.managed_assembly_path = Path.Combine(info.data_directory, "Managed", "Assembly-CSharp.dll");
            info.managed_assembly_exists = File.Exists(info.managed_assembly_path);
            if (info.managed_assembly_exists)
            {
                info.managed_assembly_bytes = new FileInfo(info.managed_assembly_path).Length;
                info.managed_assembly_sha256 = Sha256File(info.managed_assembly_path);
            }
        }
        else
        {
            info.managed_assembly_path = "";
            info.managed_assembly_exists = false;
        }

        string outputDir = info.output_is_directory ? output : Path.GetDirectoryName(output);
        if (!string.IsNullOrEmpty(outputDir))
        {
            string packPath = Path.Combine(outputDir, "Character Pack", "CharacterPack.dat");
            if (IsIos(targetId) && info.data_directory_exists)
            {
                packPath = Path.Combine(info.data_directory, "Raw", "Character Pack", "CharacterPack.dat");
            }
            info.character_pack_path = packPath;
            info.character_pack_exists = File.Exists(info.character_pack_path);
        }
        else
        {
            info.character_pack_path = "";
            info.character_pack_exists = false;
        }

        if (!info.output_is_file && !info.output_is_directory)
        {
            errors.Add("build output missing: " + output);
        }
        if (!IsAndroid(targetId) && !info.data_directory_exists)
        {
            errors.Add("build data directory missing: " + info.data_directory);
        }
        if (!IsAndroid(targetId) && !IsIos(targetId) && !info.managed_assembly_exists)
        {
            errors.Add("built Assembly-CSharp.dll missing: " + info.managed_assembly_path);
        }
        if (IsIos(targetId) && info.data_directory_exists)
        {
            string metadataPath = Path.Combine(info.data_directory, "Managed", "Metadata", "global-metadata.dat");
            if (!File.Exists(metadataPath))
            {
                errors.Add("built IL2CPP metadata missing: " + metadataPath);
            }
            if (!string.IsNullOrEmpty(outputDir))
            {
                string projectPath = Path.Combine(outputDir, "Unity-iPhone.xcodeproj", "project.pbxproj");
                if (!File.Exists(projectPath))
                {
                    errors.Add("built Xcode project missing: " + projectPath);
                }
            }
        }
        info.errors = errors.ToArray();
        bool ok = errors.Count == 0 && report != null && report.summary.result == BuildResult.Succeeded
            && (info.output_is_file || info.output_is_directory);
        info.status = ok ? "passed" : "failed";

        string dir = Path.GetDirectoryName(reportPath);
        if (!string.IsNullOrEmpty(dir))
        {
            Directory.CreateDirectory(dir);
        }
        File.WriteAllText(reportPath, JsonUtility.ToJson(info, true) + "\n");
        Debug.Log(Marker + " status=" + info.status + " target=" + targetId + " result=" + info.build_result +
            " errors=" + info.total_errors + " warnings=" + info.total_warnings +
            " size=" + info.total_size_bytes + " time_sec=" + info.total_time_sec +
            " output=" + info.output_path + " report=" + reportPath);
        if (!ok)
        {
            EditorApplication.Exit(1);
        }
    }
}
