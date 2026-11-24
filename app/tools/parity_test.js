// Parity check: the browser engine (app/engine.js) against the .NET reference cases.
// Run from the repository root:  node app/tools/parity_test.js
const path = require('path'), fs = require('fs');
const root = path.join(__dirname, '..', '..');
const G = require(path.join(root, 'app', 'engine.js'));
const model = JSON.parse(fs.readFileSync(path.join(root, 'dotnet/GCSAR.ClimateCorrection/Data/correction_coefficients.json')));
const cases = JSON.parse(fs.readFileSync(path.join(root, 'dotnet/GCSAR.ClimateCorrection.Tests/parity_cases.json')));
const eng = new G.Engine(model);
let worst = 0, fail = 0;
for (const c of cases) {
  const s = { lat: c.site.lat, lon: c.site.lon, elev: c.site.elev, siteType: c.site.site_type, measuredWindFactor: c.site.measured };
  const r = eng.resolve(s), o = eng.correct(s, c.day, r), e = c.expected;
  for (const k of ['tmax', 'tmin', 'tdew', 'rs', 'u2', 'et0_raw', 'et0', 'unc']) {
    const v = k === 'et0_raw' ? o.et0Raw : o[k], d = Math.abs(v - e[k]);
    worst = Math.max(worst, d);
    if (d > 1e-9) { fail++; console.log('FAIL', c.site.name, k, v, e[k]); }
  }
  if (r.level !== e.level || r.windSource !== e.wind_source || r.warnings.length !== e.n_warnings) { fail++; console.log('FAIL resolve', c.site.name); }
}
const F = G.Fao56, u2 = F.windTo2m(10 / 3.6, 10), x = F.extraterrestrial(187, 50.8);
const rs = (0.25 + 0.5 * 9.25 / x.N) * x.ra, ea = F.eaFromRh(21.5, 12.3, 84, 63);
const ex18 = F.pm(21.5, 12.3, ea, rs, u2, F.clearSky(x.ra, 100), 100);
console.log(`FAO-56 example 18: ET0 = ${ex18.toFixed(2)} mm/day (expected 3.88)`);
console.log(`cases ${cases.length}, failures ${fail}, worst difference ${worst.toExponential(1)}`);
process.exit(fail || Math.abs(ex18 - 3.88) > 0.01 ? 1 : 0);
