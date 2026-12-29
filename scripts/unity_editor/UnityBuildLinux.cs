using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class UnityBuildLinux
{
    private const string Marker = "[SOR-BUILD-LINUX]";
    private const int ExpectedScriptingBackendMono = 0;
    private const int ExpectedApiCompatibilityNetStandard = 6;

    [Serializable]
    public class BuildStepInfo
    {
        public string name;
        public int depth;
        public double duration_sec;
    }

    [Serializable]
    public class BuildReportInfo
    {
        public string status;
        public string generated_at_utc;
        public string unity_version;
        public string unity_platform;
        public string build_target;
        public string output_path;
        public string build_result;
        public int total_errors;
        public int total_warnings;
        public long total_size_bytes;
        public double total_time_sec;
        public string[] scenes;
        public int scene_count;
        public int standalone_scripting_backend;
        public int standalone_api_compatibility_level;
        public string company_name;
        public string product_name;
        public string bundle_version;
        public string[] steps;
        public bool output_executable_exists;
        public long output_executable_bytes;
        public string data_directory;
        public bool data_directory_exists;
        public string character_pack_path;
        public bool character_pack_exists;
        public long character_pack_bytes;
        public string character_pack_sha256;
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

    public static void Build()
    {
        string[] args = Environment.GetCommandLineArgs();
        string buildPath = ArgValue(args, "-sorBuildPath");
        string reportPath = ArgValue(args, "-sorReport");
        string projectRoot = Path.GetDirectoryName(Application.dataPath);
        if (string.IsNullOrEmpty(buildPath))
        {
            buildPath = Path.Combine(projectRoot, "..", "linux-build", "StreetsOfRogue.x86_64");
        }
        buildPath = Path.GetFullPath(buildPath);
        if (string.IsNullOrEmpty(reportPath))
        {
            reportPath = Path.Combine(projectRoot, "unity-linux-build.json");
        }
        reportPath = Path.GetFullPath(reportPath);

        BuildReportInfo info = new BuildReportInfo();
        info.generated_at_utc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        info.unity_version = Application.unityVersion;
        info.unity_platform = Application.platform.ToString();
        info.build_target = BuildTarget.StandaloneLinux64.ToString();
        info.output_path = buildPath;
        info.standalone_scripting_backend = (int)PlayerSettings.GetScriptingBackend(BuildTargetGroup.Standalone);
        info.standalone_api_compatibility_level = (int)PlayerSettings.GetApiCompatibilityLevel(BuildTargetGroup.Standalone);
        info.company_name = PlayerSettings.companyName;
        info.product_name = PlayerSettings.productName;
        info.bundle_version = PlayerSettings.bundleVersion;
        info.character_pack_path = Path.Combine(Path.GetDirectoryName(buildPath), "Character Pack", "CharacterPack.dat");
        string dataDir = buildPath;
        if (dataDir.EndsWith(".x86_64", StringComparison.OrdinalIgnoreCase))
        {
            dataDir = dataDir.Substring(0, dataDir.Length - ".x86_64".Length);
        }
        dataDir += "_Data";
        if (!Directory.Exists(dataDir) && Directory.Exists(buildPath + "_Data"))
        {
            dataDir = buildPath + "_Data";
        }
        info.data_directory = dataDir;
        info.errors = new string[0];
        info.steps = new string[0];

        List<string> errors = new List<string>();
        if (info.standalone_scripting_backend != ExpectedScriptingBackendMono)
        {
            errors.Add("Standalone scripting backend is " + info.standalone_scripting_backend +
                ", expected " + ExpectedScriptingBackendMono + " (Mono2x)");
        }
        if (info.standalone_api_compatibility_level != ExpectedApiCompatibilityNetStandard)
        {
            errors.Add("Standalone API compatibility is " + info.standalone_api_compatibility_level +
                ", expected " + ExpectedApiCompatibilityNetStandard + " (NET_Standard/.NET Standard 2.1)");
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
                string outDir = Path.GetDirectoryName(buildPath);
                if (!string.IsNullOrEmpty(outDir))
                {
                    Directory.CreateDirectory(outDir);
                }
                BuildPlayerOptions options = new BuildPlayerOptions();
                options.scenes = scenes;
                options.locationPathName = buildPath;
                options.target = BuildTarget.StandaloneLinux64;
                options.targetGroup = BuildTargetGroup.Standalone;
                options.options = BuildOptions.CompressWithLz4HC;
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
                errors.Add("BuildPipeline.BuildPlayer result: " + summary.result +
                    " errors=" + summary.totalErrors);
            }
        }
        else if (errors.Count == 0)
        {
            errors.Add("BuildPipeline.BuildPlayer returned no report");
        }

        info.output_executable_exists = File.Exists(buildPath);
        if (info.output_executable_exists)
        {
            info.output_executable_bytes = new FileInfo(buildPath).Length;
        }
        info.data_directory_exists = Directory.Exists(info.data_directory);
        info.character_pack_exists = File.Exists(info.character_pack_path);
        if (info.character_pack_exists)
        {
            info.character_pack_bytes = new FileInfo(info.character_pack_path).Length;
            info.character_pack_sha256 = Sha256File(info.character_pack_path);
        }
        if (!info.output_executable_exists)
        {
            errors.Add("build output executable missing: " + buildPath);
        }
        if (!info.data_directory_exists)
        {
            errors.Add("build data directory missing: " + info.data_directory);
        }
        if (!info.character_pack_exists)
        {
            errors.Add("post-build CharacterPack.dat copy missing: " + info.character_pack_path);
        }
        info.errors = errors.ToArray();
        bool ok = errors.Count == 0 && report != null && report.summary.result == BuildResult.Succeeded
            && info.output_executable_exists && info.data_directory_exists && info.character_pack_exists;
        info.status = ok ? "passed" : "failed";

        string dir = Path.GetDirectoryName(reportPath);
        if (!string.IsNullOrEmpty(dir))
        {
            Directory.CreateDirectory(dir);
        }
        File.WriteAllText(reportPath, JsonUtility.ToJson(info, true) + "\n");
        Debug.Log(Marker + " status=" + info.status + " result=" + info.build_result +
            " standalone_backend=" + info.standalone_scripting_backend +
            " standalone_api=" + info.standalone_api_compatibility_level +
            " errors=" + info.total_errors + " warnings=" + info.total_warnings +
            " size=" + info.total_size_bytes + " time_sec=" + info.total_time_sec +
            " output=" + info.output_path + " report=" + reportPath);
        if (!ok)
        {
            EditorApplication.Exit(1);
        }
    }
}
