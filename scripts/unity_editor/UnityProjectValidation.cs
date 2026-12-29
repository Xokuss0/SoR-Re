using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class UnityProjectValidation
{
    private const string Marker = "[SOR-VALIDATION]";

    private static readonly Regex GuidRegex = new Regex(@"guid: ([0-9a-f]{32})", RegexOptions.Compiled);
    private static readonly Regex BlockRegex = new Regex(@"^--- !u!\d+ &(-?\d+)", RegexOptions.Compiled | RegexOptions.Multiline);
    private static readonly Regex LocalRefRegex = new Regex(@"\{fileID: (-?\d+)\}", RegexOptions.Compiled);
    private static readonly Regex ExternalRefRegex = new Regex(@"\{fileID: (-?\d+), guid: ([0-9a-f]{32})", RegexOptions.Compiled);
    private static readonly Regex ScriptZeroRegex = new Regex(@"m_Script: \{fileID: 0\}", RegexOptions.Compiled);

    private static readonly HashSet<string> YamlExtensions = new HashSet<string>
    {
        ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
        ".overridecontroller", ".mixer", ".mask"
    };

    private static string ProjectRoot;
    private static string AssetsRoot;
    private static string ReportPath;
    private static readonly Dictionary<string, HashSet<string>> BlockIdCache = new Dictionary<string, HashSet<string>>();
    private static readonly List<string> Captured = new List<string>();
    private static readonly Dictionary<string, int> CapturedCategories = new Dictionary<string, int>();
    private static int CapturedErrorCount;
    private static bool LogHandlerInstalled;
    private const string CategoryDontDestroy = "legacy_edit_mode_script_side_effect:DontDestroyOnLoad_BWF_OnEnable";
    private const string CategoryDestroy = "legacy_edit_mode_script_side_effect:Destroy_tk2dSprite_OnDestroy";
    private const string CategoryUnexplained = "unexplained";

    [Serializable]
    public class AssetCheck
    {
        public string path;
        public string kind;
        public bool loaded;
        public string load_error;
        public int game_objects;
        public int components;
        public int mono_behaviours;
        public int missing_scripts;
        public int missing_scripts_getcomponents;
        public int script_file_id_zero;
        public int missing_asset_guid_references;
        public int missing_local_references;
        public int missing_external_yaml_references;
        public int missing_references_total;
        public int renderers;
        public int material_slots;
        public int unassigned_material_slots;
        public int shader_errors;
        public string[] shader_error_details;
    }

    [Serializable]
    public class MaterialCheck
    {
        public string path;
        public string shader;
        public string error;
        public int missing_guid_references;
    }

    [Serializable]
    public class ShaderCheck
    {
        public string path;
        public string name;
        public string error;
        public string[] messages;
    }

    [Serializable]
    public class ValidationReport
    {
        public string status;
        public string generated_at_utc;
        public string unity_version;
        public string unity_platform;
        public string project_path;
        public int standalone_scripting_backend;
        public int standalone_api_compatibility_level;
        public int scenes_total;
        public int scenes_loaded;
        public int scenes_failed;
        public int prefabs_total;
        public int prefabs_loaded;
        public int prefabs_failed;
        public int game_objects_total;
        public int missing_scripts_total;
        public int missing_script_file_id_zero_total;
        public int missing_asset_references_total;
        public int missing_local_references_total;
        public int missing_external_yaml_references_total;
        public int unassigned_material_slots_total;
        public int shader_errors_on_objects_total;
        public int material_assets_total;
        public int material_assets_with_errors;
        public int shader_assets_total;
        public int shader_assets_with_errors;
        public int captured_error_logs;
        public int captured_explained_error_logs;
        public int captured_unexplained_error_logs;
        public string[] captured_error_categories;
        public AssetCheck[] scenes;
        public AssetCheck[] prefabs;
        public MaterialCheck[] materials_with_errors;
        public ShaderCheck[] shaders_with_errors;
        public string[] error_log_samples;
        public string[] notes;
        public string[] global_errors;
    }

    private static void InstallLogHandler()
    {
        if (LogHandlerInstalled)
        {
            return;
        }
        LogHandlerInstalled = true;
        Application.logMessageReceived += OnLog;
    }

    private static void OnLog(string condition, string stackTrace, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert)
        {
            CapturedErrorCount++;
            string category = CategoryUnexplained;
            if (condition != null && condition.Contains("DontDestroyOnLoad"))
            {
                category = CategoryDontDestroy;
            }
            else if (condition != null && condition.Contains("Destroy may not be called from edit mode"))
            {
                category = CategoryDestroy;
            }
            int current;
            CapturedCategories.TryGetValue(category, out current);
            CapturedCategories[category] = current + 1;
            if (Captured.Count < 100)
            {
                string text = type + ": " + condition;
                if (!string.IsNullOrEmpty(stackTrace))
                {
                    text += "\n" + stackTrace;
                }
                Captured.Add(text);
            }
        }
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

    private static string NormalizeRel(string fullPath)
    {
        string rel = fullPath.Substring(ProjectRoot.Length).TrimStart(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        return rel.Replace('\\', '/');
    }

    private static string[] EnumerateAssets(string extension)
    {
        return Directory.GetFiles(AssetsRoot, "*" + extension, SearchOption.AllDirectories)
            .Select(NormalizeRel)
            .OrderBy(p => p, StringComparer.Ordinal)
            .ToArray();
    }

    private static string AbsPath(string rel)
    {
        return Path.Combine(ProjectRoot, rel.Replace('/', Path.DirectorySeparatorChar));
    }

    private static HashSet<string> GetBlockIds(string absPath)
    {
        HashSet<string> ids;
        if (BlockIdCache.TryGetValue(absPath, out ids))
        {
            return ids;
        }
        ids = null;
        try
        {
            if (File.Exists(absPath))
            {
                string text = File.ReadAllText(absPath);
                if (text.StartsWith("%YAML", StringComparison.Ordinal))
                {
                    ids = new HashSet<string>();
                    foreach (Match m in BlockRegex.Matches(text))
                    {
                        ids.Add(m.Groups[1].Value);
                    }
                }
            }
        }
        catch (Exception)
        {
            ids = null;
        }
        BlockIdCache[absPath] = ids;
        return ids;
    }

    private static AssetCheck NewCheck(string rel, string kind)
    {
        AssetCheck c = new AssetCheck();
        c.path = rel;
        c.kind = kind;
        c.loaded = false;
        c.load_error = "";
        c.shader_error_details = new string[0];
        return c;
    }

    private static void InspectObjects(GameObject[] roots, AssetCheck c, List<string> shaderDetails)
    {
        foreach (GameObject root in roots)
        {
            if (root == null)
            {
                continue;
            }
            Transform[] transforms = root.GetComponentsInChildren<Transform>(true);
            foreach (Transform t in transforms)
            {
                GameObject go = t.gameObject;
                c.game_objects++;
                int missing = GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);
                c.missing_scripts += missing;
                Component[] comps = go.GetComponents<Component>();
                c.components += comps.Length;
                int nullComps = 0;
                int monoBehaviours = 0;
                foreach (Component comp in comps)
                {
                    if (comp == null)
                    {
                        nullComps++;
                    }
                    else if (comp is MonoBehaviour)
                    {
                        monoBehaviours++;
                    }
                }
                c.missing_scripts_getcomponents += nullComps;
                c.mono_behaviours += monoBehaviours;
                foreach (Renderer r in go.GetComponents<Renderer>())
                {
                    c.renderers++;
                    Material[] mats = r.sharedMaterials;
                    c.material_slots += mats.Length;
                    foreach (Material m in mats)
                    {
                        if (m == null)
                        {
                            // Empty slots are serialized as {fileID: 0} in the original data.
                            c.unassigned_material_slots++;
                            continue;
                        }
                        Shader sh = m.shader;
                        if (sh == null || string.IsNullOrEmpty(sh.name) || sh.name == "Hidden/InternalErrorShader")
                        {
                            c.shader_errors++;
                            shaderDetails.Add(go.name + " / " + r.GetType().Name + " / " +
                                (string.IsNullOrEmpty(m.name) ? "<unnamed material>" : m.name) + " -> " +
                                (sh == null ? "<null shader>" : sh.name));
                        }
                    }
                }
            }
        }
    }

    private static void ScanYamlReferences(AssetCheck c)
    {
        string full = AbsPath(c.path);
        string text;
        try
        {
            text = File.ReadAllText(full);
        }
        catch (Exception e)
        {
            c.load_error = (string.IsNullOrEmpty(c.load_error) ? "" : c.load_error + "; ") +
                "YAML read failed: " + e.GetType().Name + ": " + e.Message;
            return;
        }
        c.script_file_id_zero = ScriptZeroRegex.Matches(text).Count;
        HashSet<string> local = new HashSet<string>();
        foreach (Match m in BlockRegex.Matches(text))
        {
            local.Add(m.Groups[1].Value);
        }
        int guidMissing = 0;
        foreach (Match m in GuidRegex.Matches(text))
        {
            string g = m.Groups[1].Value;
            if (g.StartsWith("0000000000000000", StringComparison.Ordinal))
            {
                continue;
            }
            if (string.IsNullOrEmpty(AssetDatabase.GUIDToAssetPath(g)))
            {
                guidMissing++;
            }
        }
        int localMissing = 0;
        foreach (Match m in LocalRefRegex.Matches(text))
        {
            string fid = m.Groups[1].Value;
            if (fid != "0" && !local.Contains(fid))
            {
                localMissing++;
            }
        }
        int externalMissing = 0;
        foreach (Match m in ExternalRefRegex.Matches(text))
        {
            string fid = m.Groups[1].Value;
            string g = m.Groups[2].Value;
            if (fid == "0" || g.StartsWith("0000000000000000", StringComparison.Ordinal))
            {
                continue;
            }
            string target = AssetDatabase.GUIDToAssetPath(g);
            if (string.IsNullOrEmpty(target) || !target.StartsWith("Assets/", StringComparison.Ordinal))
            {
                continue;
            }
            string ext = Path.GetExtension(target).ToLowerInvariant();
            if (!YamlExtensions.Contains(ext))
            {
                continue;
            }
            HashSet<string> ids = GetBlockIds(AbsPath(target));
            if (ids != null && !ids.Contains(fid))
            {
                externalMissing++;
            }
        }
        c.missing_asset_guid_references = guidMissing;
        c.missing_local_references = localMissing;
        c.missing_external_yaml_references = externalMissing;
        c.missing_references_total = guidMissing + localMissing + externalMissing;
    }

    private static ValidationReport Validate()
    {
        ValidationReport report = new ValidationReport();
        report.status = "failed";
        report.generated_at_utc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        report.unity_version = Application.unityVersion;
        report.unity_platform = Application.platform.ToString();
        report.project_path = ProjectRoot;
        report.standalone_scripting_backend = (int)PlayerSettings.GetScriptingBackend(BuildTargetGroup.Standalone);
        report.standalone_api_compatibility_level = (int)PlayerSettings.GetApiCompatibilityLevel(BuildTargetGroup.Standalone);
        report.notes = new string[]
        {
            "Missing scripts are counted on loaded Unity objects with GameObjectUtility.GetMonoBehavioursWithMissingScriptCount and cross-checked against null entries in GetComponents<Component>().",
            "Missing references are counted from raw scene/prefab YAML: unresolved non-builtin asset GUIDs, local fileIDs absent from the same file, and external fileIDs absent from a referenced YAML asset (binary assets such as LightingData.asset are not YAML-checked).",
            "unassigned_material_slots counts Renderer.sharedMaterials slots that are null because the original YAML has {fileID: 0} (unassigned slot), not a broken reference.",
            "Shader/material resolution errors are counted per scene/prefab from loaded Renderer.sharedMaterials (null material or null/Hidden/InternalErrorShader shader) and globally from every .mat asset and ShaderUtil.GetShaderMessages on every .shader asset.",
            "script_file_id_zero counts m_Script: {fileID: 0} occurrences in raw YAML.",
            "captured_error_logs are Editor log errors/exceptions raised while scenes open; explained ones are legacy edit-mode script side effects from the shipped game scripts (BWF managers call DontDestroyOnLoad in OnEnable; tk2dSprite.OnDestroy calls Destroy), and unexplained ones fail validation.",
            "standalone_scripting_backend and standalone_api_compatibility_level are the PlayerSettings values Unity reads for BuildTargetGroup.Standalone (expected 0=Mono2x and 6=NET_Standard/.NET Standard 2.1)."
        };
        List<string> globalErrors = new List<string>();
        List<MaterialCheck> materialErrors = new List<MaterialCheck>();
        List<ShaderCheck> shaderErrors = new List<ShaderCheck>();
        List<string> errorLogSamples = new List<string>();

        InstallLogHandler();

        string[] sceneFiles = EnumerateAssets(".unity");
        string[] prefabFiles = EnumerateAssets(".prefab");
        List<AssetCheck> scenes = new List<AssetCheck>();
        List<AssetCheck> prefabs = new List<AssetCheck>();

        foreach (string rel in sceneFiles)
        {
            AssetCheck c = NewCheck(rel, "scene");
            List<string> shaderDetails = new List<string>();
            try
            {
                Scene scene = EditorSceneManager.OpenScene(rel, OpenSceneMode.Single);
                if (scene.IsValid() && scene.isLoaded)
                {
                    c.loaded = true;
                    InspectObjects(scene.GetRootGameObjects(), c, shaderDetails);
                }
                else
                {
                    c.load_error = "OpenScene returned an invalid or unloaded scene";
                }
            }
            catch (Exception e)
            {
                c.load_error = e.GetType().Name + ": " + e.Message;
            }
            c.shader_error_details = shaderDetails.ToArray();
            ScanYamlReferences(c);
            scenes.Add(c);
        }

        foreach (string rel in prefabFiles)
        {
            AssetCheck c = NewCheck(rel, "prefab");
            List<string> shaderDetails = new List<string>();
            try
            {
                GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(rel);
                if (prefab != null)
                {
                    c.loaded = true;
                    InspectObjects(new GameObject[] { prefab }, c, shaderDetails);
                }
                else
                {
                    c.load_error = "AssetDatabase.LoadAssetAtPath<GameObject> returned null";
                }
            }
            catch (Exception e)
            {
                c.load_error = e.GetType().Name + ": " + e.Message;
            }
            c.shader_error_details = shaderDetails.ToArray();
            ScanYamlReferences(c);
            prefabs.Add(c);
        }

        string[] matFiles = EnumerateAssets(".mat");
        foreach (string rel in matFiles)
        {
            MaterialCheck mc = new MaterialCheck();
            mc.path = rel;
            mc.shader = "";
            mc.error = "";
            mc.missing_guid_references = 0;
            try
            {
                string matText = File.ReadAllText(AbsPath(rel));
                foreach (Match m in GuidRegex.Matches(matText))
                {
                    string g = m.Groups[1].Value;
                    if (g.StartsWith("0000000000000000", StringComparison.Ordinal))
                    {
                        continue;
                    }
                    if (string.IsNullOrEmpty(AssetDatabase.GUIDToAssetPath(g)))
                    {
                        mc.missing_guid_references++;
                    }
                }
                Material mat = AssetDatabase.LoadAssetAtPath<Material>(rel);
                if (mat == null)
                {
                    mc.error = "AssetDatabase.LoadAssetAtPath<Material> returned null";
                }
                else
                {
                    mc.shader = mat.shader == null ? "" : mat.shader.name;
                    if (mat.shader == null || string.IsNullOrEmpty(mat.shader.name) ||
                        mat.shader.name == "Hidden/InternalErrorShader")
                    {
                        mc.error = "unresolved shader: " + (mat.shader == null ? "<null>" : mat.shader.name);
                    }
                }
                if (mc.missing_guid_references > 0)
                {
                    string extra = "missing asset GUID references: " + mc.missing_guid_references;
                    mc.error = string.IsNullOrEmpty(mc.error) ? extra : mc.error + "; " + extra;
                }
            }
            catch (Exception e)
            {
                mc.error = e.GetType().Name + ": " + e.Message;
            }
            if (!string.IsNullOrEmpty(mc.error))
            {
                materialErrors.Add(mc);
            }
        }

        string[] shaderFiles = EnumerateAssets(".shader");
        MethodInfo getMessages = typeof(ShaderUtil).GetMethod("GetShaderMessages",
            BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static, null,
            new Type[] { typeof(Shader) }, null);
        foreach (string rel in shaderFiles)
        {
            ShaderCheck sc = new ShaderCheck();
            sc.path = rel;
            sc.name = "";
            sc.error = "";
            List<string> messages = new List<string>();
            try
            {
                Shader sh = AssetDatabase.LoadAssetAtPath<Shader>(rel);
                if (sh == null)
                {
                    sc.error = "AssetDatabase.LoadAssetAtPath<Shader> returned null";
                }
                else
                {
                    sc.name = sh.name;
                    if (string.IsNullOrEmpty(sh.name) || sh.name == "Hidden/InternalErrorShader")
                    {
                        sc.error = "unresolved shader: " + (string.IsNullOrEmpty(sh.name) ? "<empty>" : sh.name);
                    }
                    if (getMessages != null)
                    {
                        object result = getMessages.Invoke(null, new object[] { sh });
                        Array arr = result as Array;
                        if (arr != null)
                        {
                            foreach (object item in arr)
                            {
                                if (item == null)
                                {
                                    continue;
                                }
                                Type it = item.GetType();
                                object sevObj = it.GetProperty("severity") != null
                                    ? it.GetProperty("severity").GetValue(item, null)
                                    : (it.GetField("severity") != null ? it.GetField("severity").GetValue(item) : null);
                                string sev = sevObj == null ? "" : sevObj.ToString();
                                if (!sev.Equals("Error", StringComparison.OrdinalIgnoreCase))
                                {
                                    continue;
                                }
                                object msgObj = it.GetProperty("message") != null
                                    ? it.GetProperty("message").GetValue(item, null)
                                    : (it.GetField("message") != null ? it.GetField("message").GetValue(item) : null);
                                object platObj = it.GetProperty("platform") != null
                                    ? it.GetProperty("platform").GetValue(item, null)
                                    : (it.GetField("platform") != null ? it.GetField("platform").GetValue(item) : null);
                                object lineObj = it.GetProperty("line") != null
                                    ? it.GetProperty("line").GetValue(item, null)
                                    : (it.GetField("line") != null ? it.GetField("line").GetValue(item) : null);
                                messages.Add((platObj == null ? "" : platObj.ToString()) + " line " +
                                    (lineObj == null ? "?" : lineObj.ToString()) + ": " +
                                    (msgObj == null ? "" : msgObj.ToString()));
                            }
                        }
                    }
                    if (messages.Count > 0 && string.IsNullOrEmpty(sc.error))
                    {
                        sc.error = "shader compiler errors: " + messages.Count;
                    }
                }
            }
            catch (Exception e)
            {
                sc.error = e.GetType().Name + ": " + e.Message;
            }
            sc.messages = messages.ToArray();
            if (!string.IsNullOrEmpty(sc.error))
            {
                shaderErrors.Add(sc);
            }
        }

        if (getMessages == null)
        {
            globalErrors.Add("ShaderUtil.GetShaderMessages not found by reflection; shader errors rely on log parsing");
        }

        Application.logMessageReceived -= OnLog;
        LogHandlerInstalled = false;
        errorLogSamples.AddRange(Captured);

        report.scenes_total = scenes.Count;
        report.scenes_loaded = scenes.Count(x => x.loaded);
        report.scenes_failed = report.scenes_total - report.scenes_loaded;
        report.prefabs_total = prefabs.Count;
        report.prefabs_loaded = prefabs.Count(x => x.loaded);
        report.prefabs_failed = report.prefabs_total - report.prefabs_loaded;
        report.scenes = scenes.ToArray();
        report.prefabs = prefabs.ToArray();
        report.material_assets_total = matFiles.Length;
        report.material_assets_with_errors = materialErrors.Count;
        report.materials_with_errors = materialErrors.ToArray();
        report.shader_assets_total = shaderFiles.Length;
        report.shader_assets_with_errors = shaderErrors.Count;
        report.shaders_with_errors = shaderErrors.ToArray();

        int missingScripts = 0;
        int scriptZero = 0;
        int guidMissingTotal = 0;
        int localMissingTotal = 0;
        int externalMissingTotal = 0;
        int unassignedSlotTotal = 0;
        int shaderObjErrors = 0;
        int gameObjects = 0;
        foreach (AssetCheck c in scenes.Concat(prefabs))
        {
            missingScripts += Math.Max(c.missing_scripts, c.missing_scripts_getcomponents);
            scriptZero += c.script_file_id_zero;
            guidMissingTotal += c.missing_asset_guid_references;
            localMissingTotal += c.missing_local_references;
            externalMissingTotal += c.missing_external_yaml_references;
            unassignedSlotTotal += c.unassigned_material_slots;
            shaderObjErrors += c.shader_errors;
            gameObjects += c.game_objects;
        }
        int explainedErrors = 0;
        int dontDestroyCount;
        if (CapturedCategories.TryGetValue(CategoryDontDestroy, out dontDestroyCount)) explainedErrors += dontDestroyCount;
        int destroyCount;
        if (CapturedCategories.TryGetValue(CategoryDestroy, out destroyCount)) explainedErrors += destroyCount;
        int unexplainedCount;
        if (!CapturedCategories.TryGetValue(CategoryUnexplained, out unexplainedCount)) unexplainedCount = 0;
        List<string> categoryList = new List<string>();
        foreach (KeyValuePair<string, int> kv in CapturedCategories.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            categoryList.Add(kv.Key + "=" + kv.Value);
        }
        int unassignedSlotTotalForReport = unassignedSlotTotal;
        report.game_objects_total = gameObjects;
        report.missing_scripts_total = missingScripts;
        report.missing_script_file_id_zero_total = scriptZero;
        report.missing_asset_references_total = guidMissingTotal + localMissingTotal + externalMissingTotal;
        report.missing_local_references_total = localMissingTotal;
        report.missing_external_yaml_references_total = externalMissingTotal;
        report.unassigned_material_slots_total = unassignedSlotTotal;
        report.shader_errors_on_objects_total = shaderObjErrors;
        report.captured_error_logs = CapturedErrorCount;
        report.captured_explained_error_logs = explainedErrors;
        report.captured_unexplained_error_logs = unexplainedCount;
        report.captured_error_categories = categoryList.ToArray();
        report.error_log_samples = errorLogSamples.ToArray();
        report.global_errors = globalErrors.ToArray();

        bool ok = globalErrors.Count == 0
            && report.scenes_total == 4 && report.scenes_loaded == report.scenes_total && report.scenes_failed == 0
            && report.prefabs_total > 0 && report.prefabs_loaded == report.prefabs_total && report.prefabs_failed == 0
            && missingScripts == 0 && scriptZero == 0
            && report.missing_asset_references_total == 0
            && shaderObjErrors == 0
            && materialErrors.Count == 0 && shaderErrors.Count == 0
            && unexplainedCount == 0;
        report.status = ok ? "passed" : "failed";
        return report;
    }

    public static void Run()
    {
        string[] args = Environment.GetCommandLineArgs();
        ProjectRoot = ArgValue(args, "-sorProjectRoot");
        ReportPath = ArgValue(args, "-sorReport");
        if (string.IsNullOrEmpty(ProjectRoot))
        {
            ProjectRoot = Path.GetDirectoryName(Application.dataPath);
        }
        ProjectRoot = Path.GetFullPath(ProjectRoot);
        AssetsRoot = Path.Combine(ProjectRoot, "Assets");
        if (string.IsNullOrEmpty(ReportPath))
        {
            ReportPath = Path.Combine(ProjectRoot, "unity-project-validation.json");
        }
        ValidationReport report;
        try
        {
            report = Validate();
        }
        catch (Exception e)
        {
            report = new ValidationReport();
            report.status = "failed";
            report.generated_at_utc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
            report.unity_version = Application.unityVersion;
            report.global_errors = new string[] { "validation exception: " + e.GetType().Name + ": " + e.Message + "\n" + e.StackTrace };
            report.scenes = new AssetCheck[0];
            report.prefabs = new AssetCheck[0];
            report.materials_with_errors = new MaterialCheck[0];
            report.shaders_with_errors = new ShaderCheck[0];
            report.error_log_samples = Captured.ToArray();
            report.notes = new string[0];
        }
        string dir = Path.GetDirectoryName(ReportPath);
        if (!string.IsNullOrEmpty(dir))
        {
            Directory.CreateDirectory(dir);
        }
        File.WriteAllText(ReportPath, JsonUtility.ToJson(report, true) + "\n");
        Debug.Log(Marker + " status=" + report.status +
            " standalone_backend=" + report.standalone_scripting_backend +
            " standalone_api=" + report.standalone_api_compatibility_level +
            " scenes=" + report.scenes_loaded + "/" + report.scenes_total +
            " prefabs=" + report.prefabs_loaded + "/" + report.prefabs_total +
            " missing_scripts=" + report.missing_scripts_total +
            " missing_refs=" + report.missing_asset_references_total +
            " unassigned_material_slots=" + report.unassigned_material_slots_total +
            " shader_obj_errors=" + report.shader_errors_on_objects_total +
            " material_errors=" + report.material_assets_with_errors +
            " shader_errors=" + report.shader_assets_with_errors +
            " captured_error_logs=" + report.captured_error_logs +
            " captured_explained=" + report.captured_explained_error_logs +
            " captured_unexplained=" + report.captured_unexplained_error_logs +
            " report=" + ReportPath);
        if (report.status != "passed")
        {
            EditorApplication.Exit(1);
        }
    }
}
