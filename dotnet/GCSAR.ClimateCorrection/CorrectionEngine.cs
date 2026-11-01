namespace GCSAR.ClimateCorrection;

/// <summary>The site the user works on (field, farm, trial).</summary>
public sealed record SiteInfo(double Lat, double Lon, double ElevationM, SiteType SiteType = SiteType.Ordinary,
                              double? MeasuredWindFactor = null);

/// <summary>One NASA POWER day (community AG, LST): T2M_MAX, T2M_MIN, T2MDEW (°C), ALLSKY_SFC_SW_DWN (MJ m-2 d-1), WS2M (m s-1).</summary>
public sealed record NasaDay(DateTime Date, double Tmax, double Tmin, double Tdew, double Rs, double Ws2m);

public enum WindSource { CellEquation, MeasuredFactor, DefaultFactor, Raw }

/// <summary>What the engine decided for a site; computed once, reused for every day.</summary>
public sealed class SiteResolution
{
    public CorrectionLevel Level { get; init; }
    public CellEntry? Cell { get; init; }
    public RegionEntry? Region { get; init; }
    public WindSource WindSource { get; init; }
    public double WindFactor { get; init; } = 1.0;
    public double WindUncertaintyPct { get; init; }
    public List<string> WarningsAr { get; } = new();

    public string DescriptionAr => Level switch
    {
        CorrectionLevel.Cell => $"معادلة الخلية: {Cell!.NameAr} (محطة مرجعية: {Cell.ReferenceStation})",
        CorrectionLevel.Regional => $"معادلة إقليمية: {Region!.NameAr}",
        CorrectionLevel.WindOnly => "ناسا خام للحرارة والرطوبة + معامل رياح",
        _ => "ناسا خام",
    };
}

/// <summary>A corrected day, ready for the irrigation schedule or the crop model.</summary>
public sealed record CorrectedDay(
    DateTime Date, double Tmax, double Tmin, double Tdew, double Rs, double U2,
    double Et0Raw, double Et0, double Et0UncertaintyMm, CorrectionLevel Level)
{
    public double Et0Low => Math.Max(0, Et0 - Et0UncertaintyMm);
    public double Et0High => Et0 + Et0UncertaintyMm;
}

/// <summary>
/// Applies the GCSAR correction of NASA POWER to a site.
/// Order of the method (fixed for every region): correct each input with its day-of-year equation,
/// then recompute FAO-56 ET0 — never correct the final ET0 alone (errors interact, 15–31 % of the daily error).
/// </summary>
public sealed class CorrectionEngine
{
    private readonly CorrectionModel _m;

    public CorrectionEngine(CorrectionModel model) => _m = model;

    /// <summary>Engine with the coefficient file embedded in the DLL.</summary>
    public static CorrectionEngine Default() => new(CorrectionModel.LoadEmbedded());

    public CorrectionModel Model => _m;

    public SiteResolution Resolve(SiteInfo site)
    {
        var cell = _m.Cells.FirstOrDefault(c => Grid.SameCell(site.Lat, site.Lon, c.CellLat, c.CellLon));
        var region = cell is null ? _m.Regions.FirstOrDefault(r => r.Contains(site.Lat, site.Lon)) : null;
        var level = cell is not null ? CorrectionLevel.Cell : region is not null ? CorrectionLevel.Regional : CorrectionLevel.WindOnly;

        // Wind: measured factor > cell wind equation (same site type) > default factor for the site type.
        WindSource ws;
        double wf = 1.0, wu;
        string siteKey = site.SiteType.ToString().ToLowerInvariant();
        if (site.MeasuredWindFactor is double f)
        {
            ws = WindSource.MeasuredFactor; wf = f; wu = 0;
        }
        else if (cell?.U2 is not null && cell.SiteTypeOfWindCoefficients == siteKey)
        {
            ws = WindSource.CellEquation; wu = 0;           // already inside the cell's ET0 RMSE
        }
        else
        {
            var d = _m.Wind(site.SiteType);
            ws = WindSource.DefaultFactor; wf = d.Factor; wu = d.UncertaintyPct;
        }

        var res = new SiteResolution { Level = level, Cell = cell, Region = region, WindSource = ws, WindFactor = wf, WindUncertaintyPct = wu };
        foreach (var lim in _m.Limits.Where(l => l.Contains(site.Lat, site.Lon)))
            res.WarningsAr.Add(lim.MessageAr);
        if (cell is not null) res.WarningsAr.AddRange(cell.NotesAr);
        if (cell?.U2 is not null && ws == WindSource.DefaultFactor)
            res.WarningsAr.Add($"معادلة رياح الخلية خاصة بموقع «{cell.SiteTypeOfWindCoefficients}»؛ استُخدم المعامل الافتراضي لنوع موقعك");
        if (level == CorrectionLevel.WindOnly)
            res.WarningsAr.Add("لا محطة مرجعية في الخلية ولا إقليم معتمد: الحرارة والرطوبة من ناسا دون تصحيح؛ الهامش واسع");
        if (ws == WindSource.DefaultFactor)
            res.WarningsAr.Add("الرياح بمعامل افتراضي: قياس رياح لسنة واحدة في الموقع يضيّق هامش الخطأ أكثر من أي تصحيح آخر");
        return res;
    }

    public CorrectedDay Correct(SiteInfo site, NasaDay day, SiteResolution? resolution = null)
    {
        var r = resolution ?? Resolve(site);
        int doy = day.Date.DayOfYear;
        double[]? tx = r.Cell?.Tmax ?? r.Region?.Tmax, tn = r.Cell?.Tmin ?? r.Region?.Tmin, td = r.Cell?.Tdew ?? r.Region?.Tdew;

        double tmax = tx is null ? day.Tmax : Harmonic.ApplyAdditive(tx, doy, day.Tmax);
        double tmin = tn is null ? day.Tmin : Harmonic.ApplyAdditive(tn, doy, day.Tmin);
        double tdew = Math.Min(td is null ? day.Tdew : Harmonic.ApplyAdditive(td, doy, day.Tdew), tmin);
        double rs = r.Cell?.Rs is null ? day.Rs : Harmonic.ApplyMultiplicative(r.Cell.Rs, doy, day.Rs);
        double u2 = r.WindSource == WindSource.CellEquation
            ? Harmonic.ApplyMultiplicative(r.Cell!.U2!, doy, day.Ws2m)
            : day.Ws2m * r.WindFactor;

        var (ra, _) = Fao56.Extraterrestrial(doy, site.Lat);
        double rso = Fao56.ClearSky(ra, site.ElevationM);
        double et0Raw = Fao56.PenmanMonteith(day.Tmax, day.Tmin, Fao56.Es(Math.Min(day.Tdew, day.Tmin)), day.Rs, day.Ws2m, rso, site.ElevationM);
        var (rad, aero) = Fao56.PenmanMonteithTerms(tmax, tmin, Fao56.Es(tdew), rs, u2, rso, site.ElevationM);
        double et0 = rad + aero;

        // Uncertainty band (mm/d): residual error of the temperature/humidity correction, combined with the
        // wind-factor uncertainty acting on the aerodynamic term only.
        double baseMm = r.Level switch
        {
            CorrectionLevel.Cell when r.Cell!.Et0RmseMmMonthly is { Length: 12 } m => m[day.Date.Month - 1],
            CorrectionLevel.Regional => _m.Uncertainty.RegionalMm,
            _ => _m.Uncertainty.RawTRhMm,
        };
        double windMm = r.WindUncertaintyPct / 100.0 * aero;
        double unc = Math.Sqrt(baseMm * baseMm + windMm * windMm);

        return new CorrectedDay(day.Date, tmax, tmin, tdew, rs, u2, et0Raw, et0, unc, r.Level);
    }

    public IEnumerable<CorrectedDay> CorrectSeries(SiteInfo site, IEnumerable<NasaDay> days)
    {
        var r = Resolve(site);
        foreach (var d in days) yield return Correct(site, d, r);
    }
}
