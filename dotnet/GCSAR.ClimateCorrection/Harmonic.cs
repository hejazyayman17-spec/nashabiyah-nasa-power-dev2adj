namespace GCSAR.ClimateCorrection;

/// <summary>
/// Day-of-year correction equation (two harmonics). One equation per variable replaces 12 monthly
/// factors and has no jumps at month boundaries:
///   c(d) = a0 + a1·cos(ωd) + b1·sin(ωd) + a2·cos(2ωd) + b2·sin(2ωd),  ω = 2π/365.25
/// Additive variables (Tmax, Tmin, Tdew): ground = NASA + c(d).
/// Multiplicative variables (Rs, u2):     ground = NASA × c(d).
/// </summary>
public static class Harmonic
{
    public const double Omega = 2.0 * Math.PI / 365.25;

    /// <summary>c(d) for coefficients [a0, a1, b1, a2, b2] (any odd length 1 + 2k is accepted).</summary>
    public static double Evaluate(IReadOnlyList<double> c, int doy)
    {
        double v = c[0];
        for (int k = 1; 2 * k <= c.Count - 1; k++)
            v += c[2 * k - 1] * Math.Cos(k * Omega * doy) + c[2 * k] * Math.Sin(k * Omega * doy);
        return v;
    }

    public static double ApplyAdditive(IReadOnlyList<double> c, int doy, double nasa) => nasa + Evaluate(c, doy);

    public static double ApplyMultiplicative(IReadOnlyList<double> c, int doy, double nasa) => nasa * Evaluate(c, doy);
}
