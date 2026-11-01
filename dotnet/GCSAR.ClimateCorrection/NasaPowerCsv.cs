using System.Globalization;

namespace GCSAR.ClimateCorrection;

/// <summary>
/// Reader for a NASA POWER daily point CSV (community AG, LST) with columns
/// YEAR, DOY (or YEAR, MO, DY) and T2M_MAX, T2M_MIN, T2MDEW, ALLSKY_SFC_SW_DWN, WS2M. Missing = -999.
/// </summary>
public static class NasaPowerCsv
{
    public sealed record Header(double Lat, double Lon, double? CellElevationM);

    public static (Header Header, List<NasaDay> Days) Read(string path) => Parse(File.ReadAllLines(path));

    public static (Header Header, List<NasaDay> Days) Parse(IReadOnlyList<string> lines)
    {
        double lat = double.NaN, lon = double.NaN;
        double? elev = null;
        int i = 0;
        for (; i < lines.Count && !lines[i].StartsWith("-END HEADER-"); i++)
        {
            string l = lines[i];
            if (l.StartsWith("Location:"))
            {
                var p = l.Split(' ', StringSplitOptions.RemoveEmptyEntries);
                lat = Num(p[Array.IndexOf(p, "latitude") + 1]);
                lon = Num(p[Array.IndexOf(p, "longitude") + 1]);
            }
            else if (l.Contains("elevation from MERRA-2"))
                elev = Num(l.Split('=')[1].Trim().Split(' ')[0]);
        }
        var cols = lines[i + 1].Split(',').Select(s => s.Trim()).ToList();
        int C(string n) => cols.IndexOf(n);
        var days = new List<NasaDay>();
        for (int k = i + 2; k < lines.Count; k++)
        {
            if (string.IsNullOrWhiteSpace(lines[k])) continue;
            var v = lines[k].Split(',');
            int y = (int)Num(v[C("YEAR")]);
            DateTime d = C("DOY") >= 0 ? new DateTime(y, 1, 1).AddDays(Num(v[C("DOY")]) - 1)
                                       : new DateTime(y, (int)Num(v[C("MO")]), (int)Num(v[C("DY")]));
            double tx = Val(v, C("T2M_MAX")), tn = Val(v, C("T2M_MIN")), td = Val(v, C("T2MDEW")),
                   rs = Val(v, C("ALLSKY_SFC_SW_DWN")), ws = Val(v, C("WS2M"));
            if (new[] { tx, tn, td, rs, ws }.Any(double.IsNaN)) continue;   // incomplete day: skipped
            days.Add(new NasaDay(d, tx, tn, td, rs, ws));
        }
        return (new Header(lat, lon, elev), days);
    }

    private static double Num(string s) => double.Parse(s.Trim(), CultureInfo.InvariantCulture);

    private static double Val(string[] v, int idx)
    {
        if (idx < 0) return double.NaN;
        double x = Num(v[idx]);
        return x <= -998 ? double.NaN : x;
    }
}
