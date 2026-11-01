// Parity and sanity tests for GCSAR.ClimateCorrection.
// Run: dotnet run -c Release -- [path to a NASA POWER CSV for the reader test]
using System.Text.Json;
using GCSAR.ClimateCorrection;

int fails = 0, passes = 0;
void Check(string name, bool ok, string detail = "")
{
    if (ok) passes++; else { fails++; Console.WriteLine($"FAIL {name} {detail}"); }
}
bool Close(double a, double b, double rel = 1e-9, double abs = 1e-9) => Math.Abs(a - b) <= Math.Max(abs, rel * Math.Abs(b));

// 1) FAO-56 Example 18 (Uccle, 6 July): ET0 = 3.9 mm/d
{
    double tmax = 21.5, tmin = 12.3;
    double u2 = Fao56.WindTo2m(10 / 3.6, 10);
    var (ra, n) = Fao56.Extraterrestrial(187, 50.80);
    double rs = Fao56.Angstrom(9.25, n, ra);
    double ea = Fao56.EaFromRh(tmax, tmin, 84, 63);
    double et0 = Fao56.PenmanMonteith(tmax, tmin, ea, rs, u2, Fao56.ClearSky(ra, 100), 100);
    Check("FAO-56 Ex.18 u2", Math.Abs(Math.Round(u2, 2) - 2.08) < 0.01, $"{u2}");
    Check("FAO-56 Ex.18 Rs", Math.Abs(rs - 22.07) < 0.1, $"{rs}");
    Check("FAO-56 Ex.18 ET0", Math.Abs(et0 - 3.9) < 0.05, $"{et0}");
    Console.WriteLine($"FAO-56 Example 18: ET0 = {et0:F3} mm/d (FAO: 3.9)");
}

// 2) Embedded coefficient file
var engine = CorrectionEngine.Default();
Check("embedded model has cells", engine.Model.Cells.Count >= 15, $"{engine.Model.Cells.Count}");
Console.WriteLine($"Coefficient file: {engine.Model.Cells.Count} cells, {engine.Model.Regions.Count} regions, generated {engine.Model.Generated}");

// 3) Parity with the Python reference implementation
var cases = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "parity_cases.json"))).RootElement;
double worst = 0;
foreach (var c in cases.EnumerateArray())
{
    var s = c.GetProperty("site");
    var d = c.GetProperty("day");
    var e = c.GetProperty("expected");
    double? meas = s.GetProperty("measured").ValueKind == JsonValueKind.Null ? null : s.GetProperty("measured").GetDouble();
    var st = Enum.Parse<SiteType>(s.GetProperty("site_type").GetString()!, ignoreCase: true);
    var site = new SiteInfo(s.GetProperty("lat").GetDouble(), s.GetProperty("lon").GetDouble(), s.GetProperty("elev").GetDouble(), st, meas);
    var day = new NasaDay(DateTime.Parse(d.GetProperty("date").GetString()!), d.GetProperty("tmax").GetDouble(), d.GetProperty("tmin").GetDouble(),
                          d.GetProperty("tdew").GetDouble(), d.GetProperty("rs").GetDouble(), d.GetProperty("ws2m").GetDouble());
    var res = engine.Resolve(site);
    var r = engine.Correct(site, day, res);
    string tag = $"{s.GetProperty("name").GetString()} {d.GetProperty("date").GetString()}";
    foreach (var (k, v) in new[] { ("tmax", r.Tmax), ("tmin", r.Tmin), ("tdew", r.Tdew), ("rs", r.Rs), ("u2", r.U2),
                                   ("et0_raw", r.Et0Raw), ("et0", r.Et0), ("unc", r.Et0UncertaintyMm) })
    {
        double x = e.GetProperty(k).GetDouble();
        worst = Math.Max(worst, Math.Abs(v - x));
        Check($"{tag} {k}", Close(v, x), $"C# {v:R} Python {x:R}");
    }
    Check($"{tag} level", (int)r.Level == e.GetProperty("level").GetInt32(), $"{r.Level}");
    string ws = res.WindSource switch { WindSource.CellEquation => "cell", WindSource.MeasuredFactor => "measured", _ => "default" };
    Check($"{tag} wind source", ws == e.GetProperty("wind_source").GetString(), ws);
    Check($"{tag} warnings", res.WarningsAr.Count == e.GetProperty("n_warnings").GetInt32(), $"{res.WarningsAr.Count}");
}
Console.WriteLine($"Parity: {cases.GetArrayLength()} cases, largest absolute difference {worst:E2}");

// 4) Optional: NASA POWER CSV reader + whole-series run
if (args.Length > 0 && File.Exists(args[0]))
{
    var (h, days) = NasaPowerCsv.Read(args[0]);
    var site = new SiteInfo(h.Lat, h.Lon, 618, SiteType.Protected);
    var res = engine.Resolve(site);
    var series = engine.CorrectSeries(site, days).ToList();
    Console.WriteLine($"CSV: {days.Count} days, cell elevation {h.CellElevationM} m; {res.DescriptionAr}");
    Console.WriteLine($"     mean ET0 raw {series.Average(x => x.Et0Raw):F3} -> corrected {series.Average(x => x.Et0):F3} mm/d");
    foreach (var w in res.WarningsAr) Console.WriteLine($"     ! {w}");
    Check("csv days", days.Count > 300, $"{days.Count}");
}

Console.WriteLine($"\n{passes} passed, {fails} failed");
return fails == 0 ? 0 : 1;
