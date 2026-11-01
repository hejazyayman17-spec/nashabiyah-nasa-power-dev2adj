"""Reference agreement metrics (StatSuite parity). Every definition is fixed here.

Notation: O = observed (ground station), P = predicted/simulated (NASA, raw or corrected).
Missing values: pairwise deletion — a day is used only if BOTH O and P are finite (no gap filling).
All sums run over the n retained pairs.

  n            number of retained pairs
  mean_obs     Ō = Σ O / n                 mean_sim  P̄ = Σ P / n
  sd_obs       sample SD, divisor n−1       sd_sim    sample SD, divisor n−1
  MBE          Σ (P − O) / n                (positive = NASA higher)
  MAE          Σ |P − O| / n
  RMSE         sqrt( Σ (P − O)² / n )       (divisor n, not n−1)
  nRMSE_mean   100 · RMSE / Ō               (%)  ← primary nRMSE used in the project
  nRMSE_range  100 · RMSE / (max O − min O) (%)  extra
  nRMSE_sd     RMSE / sd_obs                (−)  extra (= RSR)
  r            Pearson correlation of O and P
  R2           r²
  slope, intercept   OLS regression of P (y) on O (x):  P = intercept + slope · O
  NSE (= EF)   1 − Σ (P − O)² / Σ (O − Ō)²  (Nash & Sutcliffe 1970)
  d            1 − Σ (P − O)² / Σ (|P − Ō| + |O − Ō|)²       (Willmott 1981, original)
  dr           Willmott et al. 2012 refined index, c = 2:
                 if Σ|P−O| ≤ c Σ|O−Ō|:  1 − Σ|P−O| / (c Σ|O−Ō|)   else  c Σ|O−Ō| / Σ|P−O| − 1
  KGE          1 − sqrt( (r−1)² + (α−1)² + (β−1)² ),  α = sd_sim/sd_obs, β = P̄/Ō    (Gupta et al. 2009)
  KGE_prime    1 − sqrt( (r−1)² + (γ−1)² + (β−1)² ),  γ = (sd_sim/P̄)/(sd_obs/Ō)   (Kling et al. 2012)
The SD divisor (n or n−1) cancels in α and γ, so KGE does not depend on it.
"""
import numpy as np


def agreement(obs, sim):
    o = np.asarray(obs, dtype=float)
    p = np.asarray(sim, dtype=float)
    m = np.isfinite(o) & np.isfinite(p)
    o, p = o[m], p[m]
    n = int(o.size)
    if n < 3:
        return {'n': n}
    e = p - o
    mo, mp = o.mean(), p.mean()
    so, sp = o.std(ddof=1), p.std(ddof=1)
    rmse = float(np.sqrt(np.mean(e ** 2)))
    r = float(np.corrcoef(o, p)[0, 1])
    slope, intercept = np.polyfit(o, p, 1)
    sae, sdev = np.abs(e).sum(), np.abs(o - mo).sum()
    c = 2.0
    dr = 1 - sae / (c * sdev) if sae <= c * sdev else c * sdev / sae - 1
    return {
        'n': n, 'mean_obs': mo, 'mean_sim': mp, 'sd_obs': so, 'sd_sim': sp,
        'MBE': e.mean(), 'MAE': np.abs(e).mean(), 'RMSE': rmse,
        'nRMSE_mean_%': 100 * rmse / mo if mo != 0 else np.nan,
        'nRMSE_range_%': 100 * rmse / (o.max() - o.min()),
        'nRMSE_sd': rmse / so,
        'r': r, 'R2': r * r, 'slope': float(slope), 'intercept': float(intercept),
        'NSE': 1 - (e ** 2).sum() / ((o - mo) ** 2).sum(),
        'd': 1 - (e ** 2).sum() / ((np.abs(p - mo) + np.abs(o - mo)) ** 2).sum(),
        'dr': dr,
        'KGE': 1 - np.sqrt((r - 1) ** 2 + (sp / so - 1) ** 2 + (mp / mo - 1) ** 2),
        'KGE_prime': 1 - np.sqrt((r - 1) ** 2 + ((sp / mp) / (so / mo) - 1) ** 2 + (mp / mo - 1) ** 2),
    }
