using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Formatters.Binary;
using System.Security.Cryptography;
using System.Text;

namespace SaveDumpTool
{
    internal sealed class RefComparer : IEqualityComparer<object>
    {
        public new bool Equals(object x, object y) { return object.ReferenceEquals(x, y); }
        public int GetHashCode(object o) { return RuntimeHelpers.GetHashCode(o); }
    }

    internal sealed class RestrictedBinder : SerializationBinder
    {
        // Game-shipped assemblies only. mscorlib/System hold BinaryFormatter's own primitive types.
        private static readonly HashSet<string> Allowed = new HashSet<string>
        {
            "mscorlib", "Assembly-CSharp", "System", "System.Core",
            "com.rlabrecque.steamworks.net", "UnityEngine", "UnityEngine.CoreModule",
            "UnityEngine.UI", "Rewired_Core", "GalaxyCSharp", "Mirror",
            "Newtonsoft.Json", "AstarPathfindingProject"
        };

        public bool MapCharacterPack;
        public readonly List<string> SeenAssemblies = new List<string>();
        public readonly List<string> SeenTypes = new List<string>();

        public override Type BindToType(string assemblyName, string typeName)
        {
            string simpleAsm;
            try { simpleAsm = new AssemblyName(assemblyName).Name; }
            catch { simpleAsm = assemblyName.Split(',')[0].Trim(); }
            if (!Allowed.Contains(simpleAsm))
                throw new SerializationException("Blocked assembly in binder: " + assemblyName);
            string requested = typeName;
            if (MapCharacterPack && simpleAsm == "Assembly-CSharp" &&
                (typeName == "CharacterPackData" || typeName.EndsWith(".CharacterPackData")))
            {
                typeName = "SaveGameData";
            }
            Type t = Type.GetType(typeName + ", " + assemblyName, false);
            if (t == null)
            {
                try { t = Assembly.Load(simpleAsm).GetType(typeName, false); }
                catch { }
            }
            if (t == null)
                throw new SerializationException("Type not found: " + typeName + " in " + assemblyName);
            lock (SeenAssemblies)
            {
                if (!SeenAssemblies.Contains(simpleAsm)) SeenAssemblies.Add(simpleAsm);
                string note = simpleAsm + " :: " + requested + (requested != typeName ? " -> " + typeName : "");
                if (!SeenTypes.Contains(note)) SeenTypes.Add(note);
            }
            return t;
        }
    }

    internal sealed class JsonWalker
    {
        private readonly int maxDepth;
        private readonly HashSet<object> active = new HashSet<object>(new RefComparer());

        public JsonWalker(int maxDepth) { this.maxDepth = maxDepth; }

        public void Write(TextWriter w, object o) { WriteValue(w, o, 0); }

        private static bool IsNumber(Type t)
        {
            return t == typeof(byte) || t == typeof(sbyte) || t == typeof(short) || t == typeof(ushort) ||
                   t == typeof(int) || t == typeof(uint) || t == typeof(long) || t == typeof(ulong) ||
                   t == typeof(float) || t == typeof(double) || t == typeof(decimal);
        }

        private static void WriteString(TextWriter w, string s)
        {
            w.Write('"');
            if (s != null)
            {
                foreach (char c in s)
                {
                    switch (c)
                    {
                        case '"': w.Write("\\\""); break;
                        case '\\': w.Write("\\\\"); break;
                        case '\b': w.Write("\\b"); break;
                        case '\f': w.Write("\\f"); break;
                        case '\n': w.Write("\\n"); break;
                        case '\r': w.Write("\\r"); break;
                        case '\t': w.Write("\\t"); break;
                        default:
                            if (c < 0x20 || c == 0x7f)
                                w.Write("\\u" + ((int)c).ToString("x4"));
                            else
                                w.Write(c);
                            break;
                    }
                }
            }
            w.Write('"');
        }

        private void WriteValue(TextWriter w, object o, int depth)
        {
            if (o == null) { w.Write("null"); return; }
            Type t = o.GetType();
            if (o is string) { WriteString(w, (string)o); return; }
            if (o is char) { WriteString(w, o.ToString()); return; }
            if (o is bool) { w.Write(((bool)o) ? "true" : "false"); return; }
            if (t.IsEnum) { WriteString(w, o.ToString()); return; }
            if (IsNumber(t))
            {
                if (o is float)
                {
                    float f = (float)o;
                    if (float.IsNaN(f) || float.IsInfinity(f)) { WriteString(w, f.ToString(CultureInfo.InvariantCulture)); return; }
                    w.Write(f.ToString("R", CultureInfo.InvariantCulture));
                }
                else if (o is double)
                {
                    double d = (double)o;
                    if (double.IsNaN(d) || double.IsInfinity(d)) { WriteString(w, d.ToString(CultureInfo.InvariantCulture)); return; }
                    w.Write(d.ToString("R", CultureInfo.InvariantCulture));
                }
                else
                {
                    w.Write(Convert.ToString(o, CultureInfo.InvariantCulture));
                }
                return;
            }
            if (o is Type) { WriteString(w, ((Type)o).FullName); return; }
            if (o is Delegate) { WriteString(w, o.ToString()); return; }
            if (o is byte[])
            {
                byte[] bytes = (byte[])o;
                w.Write("{\"__type__\":\"System.Byte[]\",\"length\":" + bytes.Length + ",\"base64\":");
                WriteString(w, Convert.ToBase64String(bytes));
                w.Write("}");
                return;
            }
            if (depth >= maxDepth)
            {
                w.Write("{\"__maxdepth__\":true,\"__type__\":");
                WriteString(w, t.FullName);
                w.Write("}");
                return;
            }

            bool track = !t.IsValueType;
            if (track)
            {
                if (active.Contains(o))
                {
                    w.Write("{\"__cycle__\":");
                    WriteString(w, t.FullName);
                    w.Write("}");
                    return;
                }
                active.Add(o);
            }
            try
            {
                IDictionary dict = o as IDictionary;
                if (dict != null)
                {
                    w.Write("{\"__type__\":");
                    WriteString(w, t.FullName);
                    w.Write(",\"__dict__\":[");
                    bool first = true;
                    foreach (DictionaryEntry e in dict)
                    {
                        if (!first) w.Write(',');
                        first = false;
                        w.Write("{\"key\":");
                        WriteValue(w, e.Key, depth + 1);
                        w.Write(",\"value\":");
                        WriteValue(w, e.Value, depth + 1);
                        w.Write("}");
                    }
                    w.Write("]}");
                    return;
                }
                IEnumerable en = o as IEnumerable;
                if (en != null)
                {
                    w.Write('[');
                    bool first = true;
                    foreach (object item in en)
                    {
                        if (!first) w.Write(',');
                        first = false;
                        WriteValue(w, item, depth + 1);
                    }
                    w.Write(']');
                    return;
                }
                w.Write("{\"__type__\":");
                WriteString(w, t.FullName);
                FieldInfo[] fields = t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                Array.Sort(fields, delegate(FieldInfo a, FieldInfo b) { return a.MetadataToken.CompareTo(b.MetadataToken); });
                foreach (FieldInfo f in fields)
                {
                    if (f.IsStatic || f.IsNotSerialized) continue;
                    w.Write(',');
                    WriteString(w, f.Name);
                    w.Write(':');
                    object v;
                    try { v = f.GetValue(o); }
                    catch (Exception ex) { v = "__field_error__: " + ex.GetType().Name + ": " + ex.Message; }
                    WriteValue(w, v, depth + 1);
                }
                w.Write('}');
            }
            finally
            {
                if (track) active.Remove(o);
            }
        }
    }

    internal static class Program
    {
        private static string Sha256(string path)
        {
            using (SHA256 sha = SHA256.Create())
            using (FileStream fs = File.OpenRead(path))
            {
                byte[] hash = sha.ComputeHash(fs);
                StringBuilder sb = new StringBuilder();
                foreach (byte b in hash) sb.Append(b.ToString("x2"));
                return sb.ToString();
            }
        }

        private static string Summarize(object o, int depth, int maxDepth)
        {
            if (o == null) return "null";
            Type t = o.GetType();
            if (o is string) { string s = (string)o; if (s.Length > 80) s = s.Substring(0, 80) + "..."; return "\"" + s.Replace("\r", "\\r").Replace("\n", "\\n").Replace("\t", "\\t") + "\" (string len " + ((string)o).Length + ")"; }
            if (t.IsPrimitive || t.IsEnum || o is decimal) return Convert.ToString(o, CultureInfo.InvariantCulture);
            IDictionary dict = o as IDictionary;
            if (dict != null)
            {
                if (depth >= maxDepth) return "<dict " + t.Name + " count=" + dict.Count + ">";
                var parts = new List<string>();
                int n = 0;
                foreach (DictionaryEntry e in dict)
                {
                    if (n >= 3) { parts.Add("..."); break; }
                    parts.Add(Summarize(e.Key, depth + 1, maxDepth) + " => " + Summarize(e.Value, depth + 1, maxDepth));
                    n++;
                }
                return "<dict " + t.Name + " count=" + dict.Count + ": " + string.Join("; ", parts.ToArray()) + ">";
            }
            IEnumerable en = o as IEnumerable;
            if (en != null)
            {
                int count = 0;
                object first = null;
                foreach (object item in en) { if (first == null) first = item; count++; }
                if (depth >= maxDepth) return "<seq " + t.Name + " count=" + count + ">";
                return "<seq " + t.Name + " count=" + count + (count > 0 ? " first=" + Summarize(first, depth + 1, maxDepth) : "") + ">";
            }
            return "<" + t.FullName + ">";
        }

        private static int Main(string[] args)
        {
            bool cpBind = false;
            int maxDepth = 64;
            string textPath = null;
            var pos = new List<string>();
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--characterpack-bind") cpBind = true;
                else if (args[i] == "--depth" && i + 1 < args.Length) { maxDepth = int.Parse(args[++i]); }
                else if (args[i] == "--text" && i + 1 < args.Length) { textPath = args[++i]; }
                else pos.Add(args[i]);
            }
            if (pos.Count != 2)
            {
                Console.Error.WriteLine("Usage: SaveDump [--characterpack-bind] [--depth N] [--text out.txt] <input.dat> <output.json>");
                return 1;
            }
            string input = pos[0], output = pos[1];
            try
            {
                var binder = new RestrictedBinder { MapCharacterPack = cpBind };
                object root = null;
                using (FileStream fs = File.OpenRead(input))
                {
                    BinaryFormatter bf = new BinaryFormatter();
                    bf.Binder = binder;
                    root = bf.Deserialize(fs);
                }
                if (root == null) throw new Exception("Deserialize returned null");
                string rootType = root.GetType().FullName;
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output)));
                using (var sw = new StreamWriter(output, false, new UTF8Encoding(false)))
                {
                    sw.Write("{\n  \"input\": ");
                    JsonWalker j = new JsonWalker(maxDepth);
                    // write header fields with the same escaper via a tiny helper
                    WriteJsonString(sw, Path.GetFullPath(input));
                    sw.Write(",\n  \"input_sha256\": ");
                    WriteJsonString(sw, Sha256(input));
                    sw.Write(",\n  \"input_bytes\": " + new FileInfo(input).Length);
                    sw.Write(",\n  \"mode\": ");
                    WriteJsonString(sw, cpBind ? "characterpack-bind" : "auto");
                    sw.Write(",\n  \"root_type\": ");
                    WriteJsonString(sw, rootType);
                    sw.Write(",\n  \"binder_assemblies\": [");
                    for (int i = 0; i < binder.SeenAssemblies.Count; i++) { if (i > 0) sw.Write(", "); WriteJsonString(sw, binder.SeenAssemblies[i]); }
                    sw.Write("],\n  \"binder_types\": [");
                    for (int i = 0; i < binder.SeenTypes.Count; i++) { if (i > 0) sw.Write(", "); WriteJsonString(sw, binder.SeenTypes[i]); }
                    sw.Write("],\n  \"depth_limit\": " + maxDepth + ",\n  \"data\": ");
                    j.Write(sw, root);
                    sw.Write("\n}\n");
                }
                if (textPath != null)
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(textPath)));
                    using (var tw = new StreamWriter(textPath, false, new UTF8Encoding(false)))
                    {
                        tw.WriteLine("input: " + Path.GetFullPath(input));
                        tw.WriteLine("sha256: " + Sha256(input));
                        tw.WriteLine("bytes: " + new FileInfo(input).Length);
                        tw.WriteLine("root_type: " + rootType);
                        tw.WriteLine("binder_assemblies: " + string.Join(", ", binder.SeenAssemblies.ToArray()));
                        tw.WriteLine("binder_types: " + string.Join(" | ", binder.SeenTypes.ToArray()));
                        Type rt = root.GetType();
                        FieldInfo[] fields = rt.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
                        Array.Sort(fields, delegate(FieldInfo a, FieldInfo b) { return a.MetadataToken.CompareTo(b.MetadataToken); });
                        tw.WriteLine("fields: " + fields.Length);
                        foreach (FieldInfo f in fields)
                        {
                            if (f.IsStatic || f.IsNotSerialized) continue;
                            object v;
                            try { v = f.GetValue(root); } catch (Exception ex) { v = "<err " + ex.Message + ">"; }
                            tw.WriteLine("  " + f.Name + " : " + f.FieldType.Name + " = " + Summarize(v, 0, 3));
                        }
                    }
                }
                Console.WriteLine("OK " + input + " -> " + output + " root=" + rootType + " bytes=" + new FileInfo(output).Length);
                return 0;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine("ERROR " + input + ": " + ex.GetType().FullName + ": " + ex.Message);
                Console.Error.WriteLine(ex.StackTrace);
                return 2;
            }
        }

        private static void WriteJsonString(TextWriter w, string s)
        {
            w.Write('"');
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': w.Write("\\\""); break;
                    case '\\': w.Write("\\\\"); break;
                    case '\n': w.Write("\\n"); break;
                    case '\r': w.Write("\\r"); break;
                    case '\t': w.Write("\\t"); break;
                    default:
                        if (c < 0x20 || c == 0x7f) w.Write("\\u" + ((int)c).ToString("x4"));
                        else w.Write(c);
                        break;
                }
            }
            w.Write('"');
        }
    }
}
