using System;
using System.Collections.Generic;

/// <summary>
/// Allocation-free string concat helpers for hot paths (sprite name lookups).
/// </summary>
public struct OfflinePairKey : IEquatable<OfflinePairKey>
{
	public string a;
	public string b;
	private int hash;

	public OfflinePairKey(string first, string second)
	{
		a = first ?? "";
		b = second ?? "";
		hash = (a.GetHashCode() * 397) ^ b.GetHashCode();
	}

	public bool Equals(OfflinePairKey other)
	{
		return (object)a == (object)other.a && (object)b == (object)other.b || (a == other.a && b == other.b);
	}

	public override bool Equals(object obj)
	{
		return obj is OfflinePairKey && Equals((OfflinePairKey)obj);
	}

	public override int GetHashCode()
	{
		return hash;
	}
}

public struct OfflineTripleKey : IEquatable<OfflineTripleKey>
{
	public string a;
	public string b;
	public string c;
	private int hash;

	public OfflineTripleKey(string first, string second, string third)
	{
		a = first ?? "";
		b = second ?? "";
		c = third ?? "";
		hash = ((a.GetHashCode() * 397) ^ b.GetHashCode()) * 397 ^ c.GetHashCode();
	}

	public bool Equals(OfflineTripleKey other)
	{
		return (object)a == (object)other.a && (object)b == (object)other.b && (object)c == (object)other.c || (a == other.a && b == other.b && c == other.c);
	}

	public override bool Equals(object obj)
	{
		return obj is OfflineTripleKey && Equals((OfflineTripleKey)obj);
	}

	public override int GetHashCode()
	{
		return hash;
	}
}

public static class OfflineFast
{
	private static readonly Dictionary<OfflinePairKey, string> cache2 = new Dictionary<OfflinePairKey, string>(256);
	private static readonly Dictionary<OfflineTripleKey, string> cache3 = new Dictionary<OfflineTripleKey, string>(256);

	public static string Concat2(string a, string b)
	{
		OfflinePairKey key = new OfflinePairKey(a, b);
		string result;
		if (cache2.TryGetValue(key, out result))
		{
			return result;
		}
		result = key.a + key.b;
		if (cache2.Count >= 4096)
		{
			cache2.Clear();
		}
		cache2[key] = result;
		return result;
	}

	public static string Concat3(string a, string b, string c)
	{
		OfflineTripleKey key = new OfflineTripleKey(a, b, c);
		string result;
		if (cache3.TryGetValue(key, out result))
		{
			return result;
		}
		result = key.a + key.b + key.c;
		if (cache3.Count >= 4096)
		{
			cache3.Clear();
		}
		cache3[key] = result;
		return result;
	}
}
