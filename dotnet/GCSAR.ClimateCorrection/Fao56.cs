namespace GCSAR.ClimateCorrection;

/// <summary>
/// FAO-56 daily reference evapotranspiration (Allen et al., 1998). Line-for-line port of
/// src/nashpower/fao56.py so that the platform and the research code give identical numbers.
/// Units: temperature °C, vapour pressure kPa, radiation MJ m-2 d-1, wind m s-1 at 2 m, elevation m.
/// </summary>
public static class Fao56
{
    /// <summary>Saturation vapour pressure e°(T), Eq. 11.</summary>
    public static double Es(double t) => 0.6108 * Math.Exp(17.27 * t / (t + 237.3));

    /// <summary>Dew point from actual vapour pressure (inverse of Eq. 11).</summary>
    public static double TdewFromEa(double ea)
    {
        double x = Math.Log(ea / 0.6108);
        return 237.3 * x / (17.27 - x);
    }

    /// <summary>Actual vapour pressure from RHmax/RHmin, Eq. 17 (preferred when both are measured).</summary>
    public static double EaFromRh(double tmax, double tmin, double rhmax, double rhmin) =>
        (Es(tmin) * rhmax / 100.0 + Es(tmax) * rhmin / 100.0) / 2.0;

    /// <summary>Psychrometric constant γ from elevation, Eqs. 7–8 (kPa °C-1).</summary>
    public static double Gamma(double z)
    {
        double p = 101.3 * Math.Pow((293.0 - 0.0065 * z) / 293.0, 5.26);
        return 0.000665 * p;
    }

    /// <summary>Extraterrestrial radiation Ra (Eq. 21) and daylight hours N (Eq. 34).</summary>
    public static (double Ra, double N) Extraterrestrial(int doy, double latDeg)
    {
        double lat = latDeg * Math.PI / 180.0;
        double dr = 1 + 0.033 * Math.Cos(2 * Math.PI * doy / 365.0);
        double dec = 0.409 * Math.Sin(2 * Math.PI * doy / 365.0 - 1.39);
        double ws = Math.Acos(-Math.Tan(lat) * Math.Tan(dec));
        double ra = 24.0 * 60.0 / Math.PI * 0.0820 * dr *
                    (ws * Math.Sin(lat) * Math.Sin(dec) + Math.Cos(lat) * Math.Cos(dec) * Math.Sin(ws));
        return (ra, 24.0 / Math.PI * ws);
    }

    /// <summary>Clear-sky radiation Rso, Eq. 37.</summary>
    public static double ClearSky(double ra, double z) => (0.75 + 2e-5 * z) * ra;

    /// <summary>Rs from sunshine hours, Eq. 35 (FAO default a = 0.25, b = 0.50).</summary>
    public static double Angstrom(double n, double bigN, double ra, double a = 0.25, double b = 0.50) =>
        (a + b * n / bigN) * ra;

    /// <summary>Log-profile conversion of wind to 2 m, Eq. 47 (factor 0.748 for 10 m).</summary>
    public static double WindTo2m(double uz, double zm) => uz * 4.87 / Math.Log(67.8 * zm - 5.42);

    /// <summary>
    /// FAO-56 Penman–Monteith split into its two terms (mm d-1): radiative (energy) and aerodynamic
    /// (wind × vapour-pressure deficit). G = 0 at the daily step; albedo 0.23.
    /// The split is used for the uncertainty band: a wind error acts on the aerodynamic term only.
    /// </summary>
    public static (double Radiative, double Aerodynamic) PenmanMonteithTerms(
        double tmax, double tmin, double ea, double rs, double u2, double rso, double z)
    {
        double gamma = Gamma(z);
        double t = (tmax + tmin) / 2.0;
        double esd = (Es(tmax) + Es(tmin)) / 2.0;                 // Eq. 12
        double delta = 4098.0 * Es(t) / Math.Pow(t + 237.3, 2);    // Eq. 13
        const double sigma = 4.903e-9;
        double rnl = sigma * (Math.Pow(tmax + 273.16, 4) + Math.Pow(tmin + 273.16, 4)) / 2.0
                     * (0.34 - 0.14 * Math.Sqrt(ea))
                     * (1.35 * Math.Clamp(rs / rso, 0.25, 1.0) - 0.35);   // Eq. 39
        double rn = 0.77 * rs - rnl;
        double den = delta + gamma * (1 + 0.34 * u2);
        return (0.408 * delta * rn / den, gamma * 900.0 / (t + 273.0) * u2 * (esd - ea) / den);
    }

    /// <summary>Daily ET0, mm d-1 (Eq. 6).</summary>
    public static double PenmanMonteith(double tmax, double tmin, double ea, double rs, double u2, double rso, double z)
    {
        var (r, a) = PenmanMonteithTerms(tmax, tmin, ea, rs, u2, rso, z);
        return r + a;
    }

    /// <summary>Temperature-only ET0 (Hargreaves &amp; Samani 1985; Eq. 52) — for cross-checks only.</summary>
    public static double HargreavesSamani(double tmax, double tmin, double ra) =>
        0.0023 * 0.408 * ra * ((tmax + tmin) / 2.0 + 17.8) * Math.Sqrt(Math.Max(tmax - tmin, 0));
}
