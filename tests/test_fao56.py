"""FAO-56 Example 18 (Uccle, Brussels, 6 July): ET0 = 3.9 mm/d."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from nashpower.fao56 import (angstrom, clear_sky_radiation, ea_from_rh,
                             extraterrestrial_radiation, penman_monteith, wind_to_2m)


def test_example_18():
    tmax, tmin, rhmax, rhmin = 21.5, 12.3, 84, 63
    u2 = wind_to_2m(10 / 3.6, 10)           # 10 km/h at 10 m
    Ra, N = extraterrestrial_radiation(187, 50.80)
    Rs = angstrom(9.25, N, Ra)
    ea = ea_from_rh(tmax, tmin, rhmax, rhmin)
    et0 = penman_monteith(tmax, tmin, ea, Rs, u2, clear_sky_radiation(Ra, 100), 100)
    assert abs(round(u2, 2) - 2.08) < 0.01
    assert abs(Rs - 22.07) < 0.1
    assert abs(et0 - 3.9) < 0.05
