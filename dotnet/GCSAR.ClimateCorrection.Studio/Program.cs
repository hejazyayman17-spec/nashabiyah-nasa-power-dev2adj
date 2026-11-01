// GCSAR.ClimateCorrection.Studio — standalone tool for correcting NASA POWER daily data for a Syrian site.
// Run:  dotnet run -c Release --project GCSAR.ClimateCorrection.Studio   → opens http://localhost:5077
using System.Diagnostics;
using System.Globalization;
using GCSAR.ClimateCorrection;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var engine = LoadEngine(app.Environment.ContentRootPath);

app.UseDefaultFiles();
app.UseStaticFiles();

// Summary of the coefficient file (cells, regions, wind defaults) for the interface.
app.MapGet("/api/model", () => new
{
    engine.Model.Generated,
    engine.Model.Source,
    Cells = engine.Model.Cells.Select(c => new { c.NameAr, c.CellLat, c.CellLon, c.ReferenceStation, c.Region, HasWind = c.U2 is not null, HasRs = c.Rs is not null }),
    Regions = engine.Model.Regions.Select(r => new { r.NameAr, r.Bbox, r.EvidenceAr }),
    engine.Model.WindDefaults,
});

// Resolution only (level, cell, wind source, warnings) — shown before any data is loaded.
app.MapPost("/api/resolve", (SiteDto s) => Describe(engine.Resolve(s.ToSite())));

// Full run: NASA days from an uploaded CSV text or fetched from NASA POWER, corrected for the site.
app.MapPost("/api/run", async (RunRequest req) =>
{
    List<NasaDay> days;
    NasaPowerCsv.Header header;
    try
    {
        string csv = req.Csv ?? await FetchNasaCsv(req.Site.Lat, req.Site.Lon, req.Start!, req.End!);
        (header, days) = NasaPowerCsv.Parse(csv.Replace("\r", "").Split('\n'));
    }
    catch (Exception ex)
    {
        return Results.BadRequest(new { error = "تعذّرت قراءة بيانات ناسا: " + ex.Message });
    }
    if (days.Count == 0) return Results.BadRequest(new { error = "لا توجد أيام كاملة في الملف" });

    var site = req.Site.ToSite();
    var res = engine.Resolve(site);
    var warnings = new List<string>(res.WarningsAr);
    if (!double.IsNaN(header.Lat) && !Grid.SameCell(site.Lat, site.Lon, Grid.CellCentre(header.Lat, header.Lon).Lat, Grid.CellCentre(header.Lat, header.Lon).Lon))
        warnings.Insert(0, $"تنبيه: ملف ناسا لنقطة ({header.Lat}، {header.Lon}) في خلية غير خلية الموقع — تأكد من الملف");

    var series = engine.CorrectSeries(site, days).ToList();
    var monthly = series.GroupBy(d => new { d.Date.Year, d.Date.Month })
        .Select(g => new
        {
            Ym = $"{g.Key.Year}-{g.Key.Month:00}",
            Days = g.Count(),
            Et0Raw = Math.Round(g.Average(x => x.Et0Raw), 2),
            Et0 = Math.Round(g.Average(x => x.Et0), 2),
            Unc = Math.Round(g.Average(x => x.Et0UncertaintyMm), 2),
            DiffPct = Math.Round(100 * (g.Average(x => x.Et0Raw) / g.Average(x => x.Et0) - 1), 1),
        });
    var info = Describe(res);
    return Results.Ok(new
    {
        Resolution = info with { Warnings = warnings },
        Header = new { header.Lat, header.Lon, header.CellElevationM },
        Summary = new
        {
            Days = series.Count,
            From = series[0].Date.ToString("yyyy-MM-dd"),
            To = series[^1].Date.ToString("yyyy-MM-dd"),
            Et0Raw = Math.Round(series.Average(x => x.Et0Raw), 3),
            Et0 = Math.Round(series.Average(x => x.Et0), 3),
            Unc = Math.Round(series.Average(x => x.Et0UncertaintyMm), 3),
        },
        Monthly = monthly,
        Daily = series.Select(d => new object[]
        {
            d.Date.ToString("yyyy-MM-dd"), R(d.Tmax), R(d.Tmin), R(d.Tdew), R(d.Rs), R(d.U2), R(d.Et0Raw), R(d.Et0), R(d.Et0UncertaintyMm)
        }),
    });
});

// Open the browser once the server is listening (skipped with --no-browser, e.g. for tests).
app.Lifetime.ApplicationStarted.Register(() =>
{
    var url = app.Urls.FirstOrDefault() ?? "http://localhost:5077";
    Console.WriteLine($"GCSAR — تصحيح بيانات ناسا: {url}   (Ctrl+C للإيقاف)");
    if (!args.Contains("--no-browser"))
        try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); } catch { /* no browser: open the URL manually */ }
});

app.Run();

static double R(double x) => Math.Round(x, 3);

static CorrectionEngine LoadEngine(string root)
{
    // A newer coefficient file placed next to the program overrides the embedded one.
    var p = Path.Combine(root, "correction_coefficients.json");
    return File.Exists(p) ? new CorrectionEngine(CorrectionModel.Load(p)) : CorrectionEngine.Default();
}

static ResolutionDto Describe(SiteResolution r) => new(
    (int)r.Level, r.DescriptionAr, r.Cell?.NameAr, r.Cell?.ReferenceStation, r.Region?.NameAr,
    r.WindSource switch
    {
        WindSource.CellEquation => "معادلة رياح الخلية",
        WindSource.MeasuredFactor => $"معامل مقاس ({r.WindFactor:0.00})",
        _ => $"معامل افتراضي ({r.WindFactor:0.00} ± {r.WindUncertaintyPct:0}%)",
    },
    r.WarningsAr);

static async Task<string> FetchNasaCsv(double lat, double lon, string start, string end)
{
    // NASA POWER daily point API (community AG, local solar time). Uses the system proxy settings.
    string q = string.Create(CultureInfo.InvariantCulture,
        $"https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,T2MDEW,RH2M,ALLSKY_SFC_SW_DWN,WS2M,PRECTOTCORR&community=AG&latitude={lat}&longitude={lon}&start={start.Replace("-", "")}&end={end.Replace("-", "")}&format=CSV&time-standard=LST");
    using var http = new HttpClient { Timeout = TimeSpan.FromMinutes(3) };
    var resp = await http.GetAsync(q);
    resp.EnsureSuccessStatusCode();
    return await resp.Content.ReadAsStringAsync();
}

record SiteDto(double Lat, double Lon, double Elevation, string SiteType, double? MeasuredWindFactor)
{
    public SiteInfo ToSite() => new(Lat, Lon, Elevation, Enum.Parse<SiteType>(SiteType, ignoreCase: true),
                                    MeasuredWindFactor is > 0 ? MeasuredWindFactor : null);
}

record RunRequest(SiteDto Site, string? Csv, string? Start, string? End);

record ResolutionDto(int Level, string Description, string? Cell, string? ReferenceStation, string? Region, string Wind, List<string> Warnings);
