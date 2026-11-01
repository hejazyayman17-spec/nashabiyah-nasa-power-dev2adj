namespace GCSAR.ClimateCorrection;

/// <summary>
/// NASA POWER grids. Meteorology (MERRA-2): 0.5° × 0.625°; solar (CERES): 1° × 1°.
/// Every point inside a cell receives the same daily NASA value, so corrections belong to cells.
/// </summary>
public static class Grid
{
    public const double DLat = 0.5, DLon = 0.625;

    /// <summary>Centre of the meteorological cell containing (lat, lon). Same rule as the Python exporter.</summary>
    public static (double Lat, double Lon) CellCentre(double lat, double lon) =>
        (Math.Round(DLat * Math.Floor(lat / DLat + 0.5), 4), Math.Round(DLon * Math.Floor(lon / DLon + 0.5), 4));

    public static bool SameCell(double lat, double lon, double cellLat, double cellLon)
    {
        var (a, b) = CellCentre(lat, lon);
        return Math.Abs(a - cellLat) < 1e-6 && Math.Abs(b - cellLon) < 1e-6;
    }
}
