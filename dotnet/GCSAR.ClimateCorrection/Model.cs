using System.Reflection;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace GCSAR.ClimateCorrection;

/// <summary>Site type: decides the default wind factor when no wind was measured at the site.</summary>
public enum SiteType
{
    /// <summary>Sheltered by trees or buildings (e.g. Ghouta orchards). Default wind factor 0.72.</summary>
    Protected,
    /// <summary>Ordinary agricultural site. Default 0.67 (Gaziantep, Kilis, Mafraq, Al-Nashabiyah).</summary>
    Ordinary,
    /// <summary>Open, exposed site (airfields, open plateaus). Default 1.10 (Aleppo 0.96, Damascus airport 1.25).</summary>
    Exposed,
}

/// <summary>Correction level actually applied to a site (shown to the user).</summary>
public enum CorrectionLevel
{
    /// <summary>Raw NASA POWER, nothing applied.</summary>
    Raw = 0,
    /// <summary>Raw temperature/humidity, wind factor applied.</summary>
    WindOnly = 1,
    /// <summary>Regional equation (no reference station in the site's NASA cell).</summary>
    Regional = 2,
    /// <summary>Equation of the site's own NASA cell (a reference station lies in it).</summary>
    Cell = 3,
}

public sealed class CellEntry
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("name_ar")] public string NameAr { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
    [JsonPropertyName("cell_lat")] public double CellLat { get; set; }
    [JsonPropertyName("cell_lon")] public double CellLon { get; set; }
    [JsonPropertyName("reference_station")] public string ReferenceStation { get; set; } = "";
    [JsonPropertyName("region")] public string Region { get; set; } = "";
    [JsonPropertyName("site_type")] public string SiteTypeOfWindCoefficients { get; set; } = "ordinary";
    [JsonPropertyName("tmax")] public double[]? Tmax { get; set; }
    [JsonPropertyName("tmin")] public double[]? Tmin { get; set; }
    [JsonPropertyName("tdew")] public double[]? Tdew { get; set; }
    [JsonPropertyName("rs")] public double[]? Rs { get; set; }
    [JsonPropertyName("u2")] public double[]? U2 { get; set; }
    [JsonPropertyName("et0_rmse_mm_monthly")] public double[]? Et0RmseMmMonthly { get; set; }
    [JsonPropertyName("validated")] public bool Validated { get; set; }
    [JsonPropertyName("notes_ar")] public List<string> NotesAr { get; set; } = new();
}

public sealed class RegionEntry
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("name_ar")] public string NameAr { get; set; } = "";
    /// <summary>[latMin, lonMin, latMax, lonMax]</summary>
    [JsonPropertyName("bbox")] public double[] Bbox { get; set; } = Array.Empty<double>();
    [JsonPropertyName("tmax")] public double[]? Tmax { get; set; }
    [JsonPropertyName("tmin")] public double[]? Tmin { get; set; }
    [JsonPropertyName("tdew")] public double[]? Tdew { get; set; }
    [JsonPropertyName("evidence_ar")] public string EvidenceAr { get; set; } = "";

    public bool Contains(double lat, double lon) =>
        Bbox.Length == 4 && lat >= Bbox[0] && lon >= Bbox[1] && lat <= Bbox[2] && lon <= Bbox[3];
}

public sealed class WindDefault
{
    [JsonPropertyName("factor")] public double Factor { get; set; }
    [JsonPropertyName("uncertainty_pct")] public double UncertaintyPct { get; set; }
    [JsonPropertyName("evidence_ar")] public string EvidenceAr { get; set; } = "";
}

public sealed class LimitEntry
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("lat")] public double[] Lat { get; set; } = Array.Empty<double>();
    [JsonPropertyName("lon")] public double[] Lon { get; set; } = Array.Empty<double>();
    [JsonPropertyName("message_ar")] public string MessageAr { get; set; } = "";

    public bool Contains(double lat, double lon) =>
        lat >= Lat[0] && lat <= Lat[1] && lon >= Lon[0] && lon <= Lon[1];
}

public sealed class UncertaintyDefaults
{
    [JsonPropertyName("regional_mm")] public double RegionalMm { get; set; } = 0.5;
    [JsonPropertyName("raw_t_rh_mm")] public double RawTRhMm { get; set; } = 0.8;
    [JsonPropertyName("raw_wind_pct")] public double RawWindPct { get; set; } = 35;
}

/// <summary>The coefficient file (correction_coefficients.json), produced by scripts/export_coefficients_json.py.</summary>
public sealed class CorrectionModel
{
    [JsonPropertyName("schema_version")] public int SchemaVersion { get; set; }
    [JsonPropertyName("generated")] public string Generated { get; set; } = "";
    [JsonPropertyName("source")] public string Source { get; set; } = "";
    [JsonPropertyName("cells")] public List<CellEntry> Cells { get; set; } = new();
    [JsonPropertyName("regions")] public List<RegionEntry> Regions { get; set; } = new();
    [JsonPropertyName("wind_defaults")] public Dictionary<string, WindDefault> WindDefaults { get; set; } = new();
    [JsonPropertyName("limits")] public List<LimitEntry> Limits { get; set; } = new();
    [JsonPropertyName("uncertainty_defaults")] public UncertaintyDefaults Uncertainty { get; set; } = new();

    public static CorrectionModel FromJson(string json) =>
        JsonSerializer.Deserialize<CorrectionModel>(json) ?? throw new InvalidDataException("Empty coefficient file");

    public static CorrectionModel Load(string path) => FromJson(File.ReadAllText(path));

    /// <summary>The coefficient file embedded in the DLL (works offline).</summary>
    public static CorrectionModel LoadEmbedded()
    {
        using var s = Assembly.GetExecutingAssembly()
                          .GetManifestResourceStream("GCSAR.ClimateCorrection.correction_coefficients.json")
                      ?? throw new InvalidOperationException("Embedded coefficient file not found");
        using var r = new StreamReader(s);
        return FromJson(r.ReadToEnd());
    }

    public WindDefault Wind(SiteType t) => WindDefaults[t.ToString().ToLowerInvariant()];
}
