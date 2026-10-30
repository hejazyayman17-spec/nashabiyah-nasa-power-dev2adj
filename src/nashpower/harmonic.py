"""Smooth day-of-year correction equations (harmonic / Fourier form).

Instead of 12 monthly step factors, each correction is a continuous function of the day of year d:

    c(d) = a0 + a1*cos(w d) + b1*sin(w d) + a2*cos(2 w d) + b2*sin(2 w d),   w = 2*pi/365.25

Additive variables (temperatures):      ground = NASA + c(d)
Multiplicative variables (Rs, wind, ET0): ground = NASA * c(d)
"""
import numpy as np
import pandas as pd

W = 2 * np.pi / 365.25


def basis(doy, n_harm=2):
    doy = np.asarray(doy, float)
    cols = [np.ones_like(doy)]
    for k in range(1, n_harm + 1):
        cols += [np.cos(k * W * doy), np.sin(k * W * doy)]
    return np.column_stack(cols)


def fit_additive(doy, ground, nasa, n_harm=2):
    """Least squares for ground - nasa = c(d)."""
    m = np.isfinite(ground) & np.isfinite(nasa)
    coef, *_ = np.linalg.lstsq(basis(doy[m], n_harm), (ground - nasa)[m], rcond=None)
    return coef


def fit_multiplicative(doy, ground, nasa, n_harm=2):
    """Least squares for ground = nasa * c(d)  (design matrix scaled by nasa)."""
    m = np.isfinite(ground) & np.isfinite(nasa) & (nasa > 0)
    X = basis(doy[m], n_harm) * nasa[m][:, None]
    coef, *_ = np.linalg.lstsq(X, ground[m], rcond=None)
    return coef


def evaluate(coef, doy):
    n_harm = (len(coef) - 1) // 2
    return basis(doy, n_harm) @ coef


def apply(coef, doy, nasa, kind):
    c = evaluate(coef, doy)
    return nasa + c if kind == 'add' else nasa * c


def coef_table(coefs):
    """coefs: {name: (kind, array)} -> DataFrame for publication / platform export."""
    rows = []
    for name, (kind, c) in coefs.items():
        r = {'variable': name, 'type': kind}
        r.update({k: v for k, v in zip(['a0', 'a1', 'b1', 'a2', 'b2'], c)})
        rows.append(r)
    return pd.DataFrame(rows)
