using System.Collections.Immutable;
using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;
using System.Text;
using System.Text.Json;

namespace CodeIndex;

internal sealed class NameProvider : ISignatureTypeProvider<string, object?>
{
    public string GetArrayType(string elementType, ArrayShape shape)
        => elementType + "[" + new string(',', Math.Max(0, shape.Rank - 1)) + "]";
    public string GetByReferenceType(string elementType) => "ref " + elementType;
    public string GetFunctionPointerType(MethodSignature<string> signature)
        => "delegate*<" + string.Join(",", signature.ParameterTypes) + "," + signature.ReturnType + ">";
    public string GetGenericInstantiation(string genericType, ImmutableArray<string> typeArguments)
        => genericType + "<" + string.Join(", ", typeArguments) + ">";
    public string GetGenericMethodParameter(object? genericContext, int index) => "!!" + index;
    public string GetGenericTypeParameter(object? genericContext, int index) => "!" + index;
    public string GetModifiedType(string modifier, string unmodifiedType, bool isRequired) => unmodifiedType;
    public string GetPinnedType(string elementType) => elementType;
    public string GetPointerType(string elementType) => elementType + "*";
    public string GetPrimitiveType(PrimitiveTypeCode code) => code switch
    {
        PrimitiveTypeCode.Void => "void",
        PrimitiveTypeCode.Boolean => "bool",
        PrimitiveTypeCode.Char => "char",
        PrimitiveTypeCode.SByte => "sbyte",
        PrimitiveTypeCode.Byte => "byte",
        PrimitiveTypeCode.Int16 => "short",
        PrimitiveTypeCode.UInt16 => "ushort",
        PrimitiveTypeCode.Int32 => "int",
        PrimitiveTypeCode.UInt32 => "uint",
        PrimitiveTypeCode.Int64 => "long",
        PrimitiveTypeCode.UInt64 => "ulong",
        PrimitiveTypeCode.Single => "float",
        PrimitiveTypeCode.Double => "double",
        PrimitiveTypeCode.String => "string",
        PrimitiveTypeCode.IntPtr => "nint",
        PrimitiveTypeCode.UIntPtr => "nuint",
        PrimitiveTypeCode.Object => "object",
        PrimitiveTypeCode.TypedReference => "TypedReference",
        _ => code.ToString()
    };
    public string GetSZArrayType(string elementType) => elementType + "[]";
    public string GetTypeFromDefinition(MetadataReader reader, TypeDefinitionHandle handle, byte rawTypeKind)
        => Names.FullTypeName(reader, handle);
    public string GetTypeFromReference(MetadataReader reader, TypeReferenceHandle handle, byte rawTypeKind)
        => Names.TypeRefName(reader, handle);
    public string GetTypeFromSpecification(MetadataReader reader, object? genericContext, TypeSpecificationHandle handle, byte rawTypeKind)
        => reader.GetTypeSpecification(handle).DecodeSignature(this, genericContext);
}

internal static class Names
{
    public static string FullTypeName(MetadataReader reader, TypeDefinitionHandle handle)
    {
        var td = reader.GetTypeDefinition(handle);
        string name = reader.GetString(td.Name);
        string ns = reader.GetString(td.Namespace);
        var decl = td.GetDeclaringType();
        if (!decl.IsNil)
            return FullTypeName(reader, decl) + "." + name;
        return string.IsNullOrEmpty(ns) ? name : ns + "." + name;
    }

    public static string TypeRefName(MetadataReader reader, TypeReferenceHandle handle)
    {
        var tr = reader.GetTypeReference(handle);
        string name = reader.GetString(tr.Name);
        string ns = reader.GetString(tr.Namespace);
        if (tr.ResolutionScope.Kind == HandleKind.TypeReference)
            return TypeRefName(reader, (TypeReferenceHandle)tr.ResolutionScope) + "." + name;
        return string.IsNullOrEmpty(ns) ? name : ns + "." + name;
    }

    public static string TypeHandleName(MetadataReader reader, EntityHandle handle)
    {
        if (handle.IsNil) return "";
        return handle.Kind switch
        {
            HandleKind.TypeDefinition => FullTypeName(reader, (TypeDefinitionHandle)handle),
            HandleKind.TypeReference => TypeRefName(reader, (TypeReferenceHandle)handle),
            HandleKind.TypeSpecification => reader.GetTypeSpecification((TypeSpecificationHandle)handle)
                .DecodeSignature(new NameProvider(), null),
            _ => handle.Kind.ToString()
        };
    }

    public static string AttributeTypeName(MetadataReader reader, CustomAttribute ca)
    {
        var ctor = ca.Constructor;
        EntityHandle parent = default;
        if (ctor.Kind == HandleKind.MemberReference)
            parent = reader.GetMemberReference((MemberReferenceHandle)ctor).Parent;
        else if (ctor.Kind == HandleKind.MethodDefinition)
        {
            var md = reader.GetMethodDefinition((MethodDefinitionHandle)ctor);
            parent = md.GetDeclaringType();
        }
        var full = TypeHandleName(reader, parent);
        if (full.EndsWith("Attribute", StringComparison.Ordinal) && full.Length > "Attribute".Length)
            full = full[..^"Attribute".Length];
        return full;
    }

    public static List<string> Attributes(MetadataReader reader, CustomAttributeHandleCollection attrs)
    {
        var list = new List<string>();
        foreach (var h in attrs)
        {
            try { list.Add(AttributeTypeName(reader, reader.GetCustomAttribute(h))); }
            catch { list.Add("?"); }
        }
        list.Sort(StringComparer.Ordinal);
        return list;
    }
}

internal static class Program
{
    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        WriteIndented = false
    };

    private static int Main(string[] args)
    {
        string root = Environment.GetEnvironmentVariable("SOR_ROOT") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "SoR-RE");
        string game = Environment.GetEnvironmentVariable("SOR_GAME") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local/share/Steam/steamapps/common/Streets of Rogue");
        string dataDir = Path.Combine(game, "StreetsOfRogueLinux_Data");
        string managed = args.Length > 0 ? args[0] : Path.Combine(dataDir, "Managed");
        string outPath = args.Length > 1 ? args[1] : Path.Combine(root, "analysis", "code-index.jsonl");
        string summaryPath = args.Length > 2 ? args[2] : Path.Combine(root, "reports", "code-index-summary.json");

        string[] skipPrefixes = { "Unity", "System", "mscorlib", "Mono.", "netstandard", "Microsoft." };
        var asmNames = new List<string>();
        using (var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(dataDir, "ScriptingAssemblies.json"))))
        {
            foreach (var el in doc.RootElement.GetProperty("names").EnumerateArray())
            {
                string n = el.GetString() ?? "";
                if (skipPrefixes.Any(p => n.StartsWith(p, StringComparison.Ordinal))) continue;
                if (!asmNames.Contains(n)) asmNames.Add(n);
            }
        }

        Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
        Directory.CreateDirectory(Path.GetDirectoryName(summaryPath)!);

        var provider = new NameProvider();
        long totalTypes = 0, totalFields = 0, totalMethods = 0;
        var perAssembly = new List<object>();
        var kindTotals = new SortedDictionary<string, int>(StringComparer.Ordinal);
        using var fsOut = new FileStream(outPath, FileMode.Create, FileAccess.Write, FileShare.Read);
        using var sw = new StreamWriter(fsOut, new UTF8Encoding(false));

        foreach (var asmFile in asmNames)
        {
            string dll = Path.Combine(managed, asmFile);
            if (!File.Exists(dll))
            {
                Console.Error.WriteLine($"MISSING {dll}");
                continue;
            }
            string asmShort = Path.GetFileNameWithoutExtension(asmFile);
            using var fs = File.OpenRead(dll);
            using var pe = new PEReader(fs);
            var reader = pe.GetMetadataReader();
            string asmVersion = "";
            if (reader.IsAssembly)
            {
                var ad = reader.GetAssemblyDefinition();
                asmVersion = ad.Version.ToString();
            }
            int aTypes = 0, aFields = 0, aMethods = 0;
            foreach (var tdh in reader.TypeDefinitions)
            {
                var td = reader.GetTypeDefinition(tdh);
                string simpleName = reader.GetString(td.Name);
                string ns = reader.GetString(td.Namespace);
                var declHandle = td.GetDeclaringType();
                string? declaring = declHandle.IsNil ? null : Names.FullTypeName(reader, declHandle);
                string fullName = declaring is null
                    ? (string.IsNullOrEmpty(ns) ? simpleName : ns + "." + simpleName)
                    : declaring + "." + simpleName;
                string baseName = td.BaseType.IsNil ? "" : Names.TypeHandleName(reader, td.BaseType);
                string kind = "class";
                if ((td.Attributes & TypeAttributes.Interface) != 0) kind = "interface";
                else if (baseName == "System.Enum") kind = "enum";
                else if (baseName == "System.ValueType") kind = "struct";
                else if (baseName == "System.MulticastDelegate" || baseName == "System.Delegate") kind = "delegate";
                kindTotals[kind] = kindTotals.GetValueOrDefault(kind) + 1;

                var interfaces = new List<string>();
                foreach (var ih in td.GetInterfaceImplementations())
                {
                    try { interfaces.Add(Names.TypeHandleName(reader, reader.GetInterfaceImplementation(ih).Interface)); }
                    catch { interfaces.Add("?"); }
                }
                interfaces.Sort(StringComparer.Ordinal);

                var typeAttrs = Names.Attributes(reader, td.GetCustomAttributes());
                string visibility = (td.Attributes & TypeAttributes.VisibilityMask) switch
                {
                    TypeAttributes.Public or TypeAttributes.NestedPublic => "public",
                    TypeAttributes.NestedPrivate => "private",
                    TypeAttributes.NestedFamily => "protected",
                    TypeAttributes.NestedAssembly => "internal",
                    TypeAttributes.NestedFamORAssem => "protected internal",
                    TypeAttributes.NestedFamANDAssem => "private protected",
                    _ => "internal"
                };

                var fields = new List<Dictionary<string, object?>>();
                foreach (var fh in td.GetFields())
                {
                    try
                    {
                        var fd = reader.GetFieldDefinition(fh);
                        string ftype;
                        try { ftype = fd.DecodeSignature(provider, null); } catch { ftype = "?"; }
                        var fattrs = Names.Attributes(reader, fd.GetCustomAttributes());
                        var fa = fd.Attributes;
                        string fvis = (fa & FieldAttributes.FieldAccessMask) switch
                        {
                            FieldAttributes.Public => "public",
                            FieldAttributes.Private => "private",
                            FieldAttributes.Family => "protected",
                            FieldAttributes.Assembly => "internal",
                            FieldAttributes.FamORAssem => "protected internal",
                            FieldAttributes.FamANDAssem => "private protected",
                            _ => "private"
                        };
                        fields.Add(new Dictionary<string, object?>
                        {
                            ["name"] = reader.GetString(fd.Name),
                            ["type"] = ftype,
                            ["visibility"] = fvis,
                            ["static"] = (fa & FieldAttributes.Static) != 0,
                            ["readonly"] = (fa & FieldAttributes.InitOnly) != 0,
                            ["literal"] = (fa & FieldAttributes.Literal) != 0,
                            ["attributes"] = fattrs,
                            ["token"] = "0x" + MetadataTokens.GetToken(fh).ToString("X8"),
                        });
                        aFields++; totalFields++;
                    }
                    catch (Exception e)
                    {
                        fields.Add(new Dictionary<string, object?> { ["name"] = "?", ["error"] = e.Message });
                    }
                }

                var methods = new List<Dictionary<string, object?>>();
                foreach (var mh in td.GetMethods())
                {
                    try
                    {
                        var md = reader.GetMethodDefinition(mh);
                        string mname = reader.GetString(md.Name);
                        string ret = "?";
                        var plist = new List<Dictionary<string, object?>>();
                        int genericCount = 0;
                        try
                        {
                            var sig = md.DecodeSignature(provider, null);
                            ret = sig.ReturnType;
                            genericCount = sig.GenericParameterCount;
                            var pnames = new Dictionary<int, string>();
                            foreach (var ph in md.GetParameters())
                            {
                                var p = reader.GetParameter(ph);
                                pnames[p.SequenceNumber] = reader.GetString(p.Name);
                            }
                            for (int i = 0; i < sig.ParameterTypes.Length; i++)
                            {
                                string pn = pnames.TryGetValue(i + 1, out var n) ? n : $"arg{i}";
                                plist.Add(new Dictionary<string, object?> { ["name"] = pn, ["type"] = sig.ParameterTypes[i] });
                            }
                        }
                        catch { }
                        var mattrs = Names.Attributes(reader, md.GetCustomAttributes());
                        var ma = md.Attributes;
                        string mvis = (ma & MethodAttributes.MemberAccessMask) switch
                        {
                            MethodAttributes.Public => "public",
                            MethodAttributes.Private => "private",
                            MethodAttributes.Family => "protected",
                            MethodAttributes.Assembly => "internal",
                            MethodAttributes.FamORAssem => "protected internal",
                            MethodAttributes.FamANDAssem => "private protected",
                            _ => "private"
                        };
                        methods.Add(new Dictionary<string, object?>
                        {
                            ["name"] = mname,
                            ["return"] = ret,
                            ["parameters"] = plist,
                            ["visibility"] = mvis,
                            ["static"] = (ma & MethodAttributes.Static) != 0,
                            ["virtual"] = (ma & MethodAttributes.Virtual) != 0,
                            ["abstract"] = (ma & MethodAttributes.Abstract) != 0,
                            ["generic_parameter_count"] = genericCount,
                            ["attributes"] = mattrs,
                            ["token"] = "0x" + MetadataTokens.GetToken(mh).ToString("X8"),
                        });
                        aMethods++; totalMethods++;
                    }
                    catch (Exception e)
                    {
                        methods.Add(new Dictionary<string, object?> { ["name"] = "?", ["error"] = e.Message });
                    }
                }

                var rec = new Dictionary<string, object?>
                {
                    ["assembly"] = asmShort,
                    ["assembly_version"] = asmVersion,
                    ["namespace"] = ns,
                    ["type"] = simpleName,
                    ["full_name"] = fullName,
                    ["declaring_type"] = declaring,
                    ["kind"] = kind,
                    ["visibility"] = visibility,
                    ["base"] = baseName,
                    ["interfaces"] = interfaces,
                    ["attributes"] = typeAttrs,
                    ["fields"] = fields,
                    ["methods"] = methods,
                    ["token"] = "0x" + MetadataTokens.GetToken(tdh).ToString("X8"),
                };
                sw.WriteLine(JsonSerializer.Serialize(rec, JsonOpts));
                aTypes++; totalTypes++;
            }
            perAssembly.Add(new { assembly = asmShort, version = asmVersion, types = aTypes, fields = aFields, methods = aMethods });
            Console.WriteLine($"[CodeIndex] {asmShort}: types={aTypes} fields={aFields} methods={aMethods}");
        }
        sw.Flush();

        var summary = new Dictionary<string, object?>
        {
            ["assemblies"] = perAssembly.Count,
            ["types"] = totalTypes,
            ["fields"] = totalFields,
            ["methods"] = totalMethods,
            ["kinds"] = kindTotals,
            ["per_assembly"] = perAssembly,
            ["output_bytes"] = new FileInfo(outPath).Length,
            ["output"] = outPath,
        };
        File.WriteAllText(summaryPath, JsonSerializer.Serialize(summary, new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine($"[CodeIndex] TOTAL assemblies={perAssembly.Count} types={totalTypes} fields={totalFields} methods={totalMethods} bytes={new FileInfo(outPath).Length}");
        return 0;
    }
}
