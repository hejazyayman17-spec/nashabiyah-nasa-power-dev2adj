/* GCSAR NASA POWER correction engine — line-for-line port of dotnet/GCSAR.ClimateCorrection
 * (Fao56.cs, Harmonic.cs, Grid.cs, CorrectionEngine.cs), itself a port of src/nashpower.
 * Units: °C, kPa, MJ m-2 d-1, m s-1 at 2 m, m. */
(function (root) {
  'use strict';

  /* ---------------- FAO-56 ---------------- */
  const Fao56 = {
    es: t => 0.6108 * Math.exp(17.27 * t / (t + 237.3)),                       // Eq. 11
    tdewFromEa: ea => { const x = Math.log(ea / 0.6108); return 237.3 * x / (17.27 - x); },
    eaFromRh: (tmax, tmin, rhmax, rhmin) =>                                    // Eq. 17
      (Fao56.es(tmin) * rhmax / 100 + Fao56.es(tmax) * rhmin / 100) / 2,
    eaFromRhMean: (tmax, tmin, rhmean) =>                                      // Eq. 19
      rhmean / 100 * (Fao56.es(tmax) + Fao56.es(tmin)) / 2,
    gamma: z => 0.000665 * 101.3 * Math.pow((293 - 0.0065 * z) / 293, 5.26),  // Eqs. 7-8
    extraterrestrial(doy, latDeg) {                                            // Eqs. 21, 34
      const lat = latDeg * Math.PI / 180;
      const dr = 1 + 0.033 * Math.cos(2 * Math.PI * doy / 365);
      const dec = 0.409 * Math.sin(2 * Math.PI * doy / 365 - 1.39);
      const ws = Math.acos(-Math.tan(lat) * Math.tan(dec));
      const ra = 24 * 60 / Math.PI * 0.0820 * dr *
        (ws * Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.sin(ws));
      return { ra, N: 24 / Math.PI * ws };
    },
    clearSky: (ra, z) => (0.75 + 2e-5 * z) * ra,                               // Eq. 37
    windTo2m: (uz, zm) => uz * 4.87 / Math.log(67.8 * zm - 5.42),              // Eq. 47
    terms(tmax, tmin, ea, rs, u2, rso, z) {                                    // Eq. 6, G = 0
      const g = Fao56.gamma(z), t = (tmax + tmin) / 2;
      const esd = (Fao56.es(tmax) + Fao56.es(tmin)) / 2;
      const delta = 4098 * Fao56.es(t) / Math.pow(t + 237.3, 2);
      const rnl = 4.903e-9 * (Math.pow(tmax + 273.16, 4) + Math.pow(tmin + 273.16, 4)) / 2 *
        (0.34 - 0.14 * Math.sqrt(ea)) * (1.35 * Math.min(Math.max(rs / rso, 0.25), 1) - 0.35);
      const rn = 0.77 * rs - rnl;
      const den = delta + g * (1 + 0.34 * u2);
      return { rad: 0.408 * delta * rn / den, aero: g * 900 / (t + 273) * u2 * (esd - ea) / den };
    },
    pm(tmax, tmin, ea, rs, u2, rso, z) { const r = Fao56.terms(tmax, tmin, ea, rs, u2, rso, z); return r.rad + r.aero; },
  };

  /* ---------------- day-of-year equations ---------------- */
  const OMEGA = 2 * Math.PI / 365.25;
  const Harmonic = {
    evaluate(c, doy) {
      let v = c[0];
      for (let k = 1; 2 * k <= c.length - 1; k++)
        v += c[2 * k - 1] * Math.cos(k * OMEGA * doy) + c[2 * k] * Math.sin(k * OMEGA * doy);
      return v;
    },
    add: (c, doy, x) => x + Harmonic.evaluate(c, doy),
    mult: (c, doy, x) => x * Harmonic.evaluate(c, doy),
  };

  /* ---------------- NASA POWER meteorological grid (MERRA-2, 0.5° × 0.625°) ---------------- */
  const Grid = {
    dLat: 0.5, dLon: 0.625,
    round4: x => Math.round(x * 1e4) / 1e4,
    centre: (lat, lon) => ({ lat: Grid.round4(0.5 * Math.floor(lat / 0.5 + 0.5)), lon: Grid.round4(0.625 * Math.floor(lon / 0.625 + 0.5)) }),
    sameCell(lat, lon, cLat, cLon) { const c = Grid.centre(lat, lon); return Math.abs(c.lat - cLat) < 1e-6 && Math.abs(c.lon - cLon) < 1e-6; },
  };

  const LEVEL = { Raw: 0, WindOnly: 1, Regional: 2, Cell: 3 };
  const SITE_TYPES = ['protected', 'ordinary', 'exposed'];

  function doyOf(dateStr) {               // 'YYYY-MM-DD' -> day of year (UTC, no timezone drift)
    const y = +dateStr.slice(0, 4), m = +dateStr.slice(5, 7), d = +dateStr.slice(8, 10);
    return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(y, 0, 1)) / 86400000) + 1;
  }

  /* ---------------- engine ---------------- */
  function Engine(model) {
    this.model = model;
  }

  /** site: {lat, lon, elev, siteType: 'protected'|'ordinary'|'exposed', measuredWindFactor: number|null} */
  Engine.prototype.resolve = function (site) {
    const m = this.model;
    const cell = m.cells.find(c => Grid.sameCell(site.lat, site.lon, c.cell_lat, c.cell_lon)) || null;
    const region = cell ? null : (m.regions.find(r => r.bbox && r.bbox.length === 4 &&
      site.lat >= r.bbox[0] && site.lon >= r.bbox[1] && site.lat <= r.bbox[2] && site.lon <= r.bbox[3]) || null);
    const level = cell ? LEVEL.Cell : region ? LEVEL.Regional : LEVEL.WindOnly;
    const siteKey = site.siteType;
    let windSource, wf = 1, wu;
    if (site.measuredWindFactor != null && site.measuredWindFactor > 0) {
      windSource = 'measured'; wf = site.measuredWindFactor; wu = 0;
    } else if (cell && cell.u2 && (cell.site_type || 'ordinary') === siteKey) {
      windSource = 'cell'; wu = 0;
    } else {
      const d = m.wind_defaults[siteKey];
      if (!d) throw new Error('نوع الموقع غير معروف في ملف المعاملات: ' + siteKey);
      windSource = 'default'; wf = d.factor; wu = d.uncertainty_pct;
    }
    const warnings = [];
    for (const l of m.limits || [])
      if (site.lat >= l.lat[0] && site.lat <= l.lat[1] && site.lon >= l.lon[0] && site.lon <= l.lon[1]) warnings.push(l.message_ar);
    if (cell) warnings.push(...(cell.notes_ar || []));
    if (cell && cell.u2 && windSource === 'default')
      warnings.push(`معادلة رياح الخلية خاصة بموقع «${cell.site_type}»؛ استُخدم المعامل الافتراضي لنوع موقعك`);
    if (level === LEVEL.WindOnly)
      warnings.push('لا محطة مرجعية في الخلية ولا إقليم معتمد: الحرارة والرطوبة من ناسا دون تصحيح؛ الهامش واسع');
    if (windSource === 'default')
      warnings.push('الرياح بمعامل افتراضي: قياس رياح لسنة واحدة في الموقع يضيّق هامش الخطأ أكثر من أي تصحيح آخر');
    return { level, cell, region, windSource, windFactor: wf, windUncertaintyPct: wu, warnings };
  };

  /** day: {date:'YYYY-MM-DD', tmax, tmin, tdew, rs, ws2m} */
  Engine.prototype.correct = function (site, day, res) {
    const r = res || this.resolve(site), m = this.model;
    const doy = doyOf(day.date);
    const src = r.cell || r.region || {};
    const tmax = src.tmax ? Harmonic.add(src.tmax, doy, day.tmax) : day.tmax;
    const tmin = src.tmin ? Harmonic.add(src.tmin, doy, day.tmin) : day.tmin;
    const tdew = Math.min(src.tdew ? Harmonic.add(src.tdew, doy, day.tdew) : day.tdew, tmin);
    const rs = r.cell && r.cell.rs ? Harmonic.mult(r.cell.rs, doy, day.rs) : day.rs;
    const u2 = r.windSource === 'cell' ? Harmonic.mult(r.cell.u2, doy, day.ws2m) : day.ws2m * r.windFactor;

    const { ra } = Fao56.extraterrestrial(doy, site.lat);
    const rso = Fao56.clearSky(ra, site.elev);
    const et0Raw = Fao56.pm(day.tmax, day.tmin, Fao56.es(Math.min(day.tdew, day.tmin)), day.rs, day.ws2m, rso, site.elev);
    const t = Fao56.terms(tmax, tmin, Fao56.es(tdew), rs, u2, rso, site.elev);
    const et0 = t.rad + t.aero;

    const month = +day.date.slice(5, 7);
    let baseMm;
    if (r.level === LEVEL.Cell && r.cell.et0_rmse_mm_monthly && r.cell.et0_rmse_mm_monthly.length === 12) baseMm = r.cell.et0_rmse_mm_monthly[month - 1];
    else if (r.level === LEVEL.Regional) baseMm = m.uncertainty_defaults.regional_mm;
    else baseMm = m.uncertainty_defaults.raw_t_rh_mm;
    const windMm = r.windUncertaintyPct / 100 * t.aero;
    const unc = Math.sqrt(baseMm * baseMm + windMm * windMm);
    return { date: day.date, doy, tmax, tmin, tdew, rs, u2, et0Raw, et0, unc, rad: t.rad, aero: t.aero, level: r.level, rso };
  };

  Engine.prototype.correctSeries = function (site, days) {
    const r = this.resolve(site);
    return { resolution: r, days: days.map(d => ({ nasa: d, ...this.correct(site, d, r) })) };
  };

  /* ---------------- agreement metrics (src/nashpower/stat_metrics.py) ---------------- */
  function agreement(obs, sim) {
    const o = [], p = [];
    for (let i = 0; i < obs.length; i++) if (Number.isFinite(obs[i]) && Number.isFinite(sim[i])) { o.push(obs[i]); p.push(sim[i]); }
    const n = o.length;
    if (n < 3) return { n };
    const mean = a => a.reduce((s, x) => s + x, 0) / a.length;
    const mo = mean(o), mp = mean(p);
    const sd = (a, mu) => Math.sqrt(a.reduce((s, x) => s + (x - mu) ** 2, 0) / (a.length - 1));
    const so = sd(o, mo), sp = sd(p, mp);
    const e = p.map((x, i) => x - o[i]);
    const rmse = Math.sqrt(mean(e.map(x => x * x)));
    let sxy = 0, sxx = 0, syy = 0;
    for (let i = 0; i < n; i++) { sxy += (o[i] - mo) * (p[i] - mp); sxx += (o[i] - mo) ** 2; syy += (p[i] - mp) ** 2; }
    const r = sxy / Math.sqrt(sxx * syy), slope = sxy / sxx, intercept = mp - slope * mo;
    const sae = e.reduce((s, x) => s + Math.abs(x), 0), sdev = o.reduce((s, x) => s + Math.abs(x - mo), 0), c = 2;
    const dr = sae <= c * sdev ? 1 - sae / (c * sdev) : c * sdev / sae - 1;
    const se2 = e.reduce((s, x) => s + x * x, 0);
    return {
      n, mean_obs: mo, mean_sim: mp, sd_obs: so, sd_sim: sp,
      MBE: mean(e), MAE: sae / n, RMSE: rmse,
      nRMSE_mean: mo !== 0 ? 100 * rmse / mo : NaN,
      bias_pct: mo !== 0 ? 100 * (mp - mo) / mo : NaN,
      r, R2: r * r, slope, intercept,
      NSE: 1 - se2 / sxx,
      d: 1 - se2 / o.reduce((s, x, i) => s + (Math.abs(p[i] - mo) + Math.abs(x - mo)) ** 2, 0),
      dr,
      KGE: 1 - Math.sqrt((r - 1) ** 2 + (sp / so - 1) ** 2 + (mp / mo - 1) ** 2),
    };
  }

  const api = { Fao56, Harmonic, Grid, Engine, LEVEL, SITE_TYPES, doyOf, agreement };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.GCSAR = api;
})(typeof window !== 'undefined' ? window : this);
