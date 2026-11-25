/* GCSAR — corrected ET0 from NASA POWER: UI layer. All computation runs in the browser (engine.js). */
(function () {
  'use strict';
  const { Engine, Grid, Fao56, agreement, doyOf } = window.GCSAR;
  const MODEL = window.GCSAR_MODEL;
  const engine = new Engine(MODEL);
  const $ = id => document.getElementById(id);

  /* ---------------- presets (coordinates from the project's station files) ---------------- */
  const PRESETS = [
    ['النشابية — محطة البحوث (ريف دمشق)', 33.503078, 36.486778, 618, 'protected'],
    ['مطار دمشق الدولي', 33.4115, 36.5156, 616, 'exposed'],
    ['القنيطرة', 33.125, 35.8222, 941, 'ordinary'],
    ['المفرق (حوران)', 32.356, 36.259, 683, 'ordinary'],
    ['إربد (وادي اليرموك)', 32.55, 35.85, 600, 'ordinary'],
    ['حمص', 34.7292, 36.725, 483, 'ordinary'],
    ['حماة', 35.12, 36.70, 300, 'ordinary'],
    ['اللاذقية', 35.52, 35.78, 7, 'ordinary'],
    ['طرطوس', 34.8711, 35.8825, 5, 'ordinary'],
    ['حلب — المطار', 36.18, 37.224, 393, 'exposed'],
    ['تدمر', 34.557, 38.317, 403, 'ordinary'],
    ['دير الزور', 35.336, 40.141, 210, 'ordinary'],
    ['البوكمال', 34.45, 40.92, 175, 'ordinary'],
    ['الرقة', 35.95, 39.009, 250, 'ordinary'],
    ['الحسكة', 36.507, 40.747, 300, 'ordinary'],
    ['القامشلي', 37.052, 41.231, 450, 'ordinary'],
    ['البادية — موقع دون محطة', 33.9, 38.9, 650, 'ordinary'],
    ['السويداء', 32.709, 36.566, 1000, 'ordinary'],
  ];

  /* ---------------- state ---------------- */
  const S = { result: null, src: 'fetch', fileDays: null, fileHeader: null, chartMode: 'daily', chart: null, cmpChart: null,
              station: null, comparison: null, map: null, marker: null, cellRect: null };

  /* ---------------- helpers ---------------- */
  const fmt = (v, d = 2) => (v === null || v === undefined || !Number.isFinite(v)) ? '—' : Number(v).toFixed(d);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const iso = d => d.toISOString().slice(0, 10);
  const MONTHS = ['كانون الثاني', 'شباط', 'آذار', 'نيسان', 'أيار', 'حزيران', 'تموز', 'آب', 'أيلول', 'تشرين الأول', 'تشرين الثاني', 'كانون الأول'];
  const monthLabel = ym => `${MONTHS[+ym.slice(5, 7) - 1]} ${ym.slice(0, 4)}`;
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function setStatus(t, err) { const s = $('status'); s.textContent = t || ''; s.classList.toggle('err', !!err); }
  let toastT;
  function toast(t) { const el = $('toast'); el.textContent = t; el.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => el.hidden = true, 5000); }

  function readSite() {
    const wf = parseFloat($('windF').value);
    return {
      lat: parseFloat($('lat').value), lon: parseFloat($('lon').value), elev: parseFloat($('elev').value),
      siteType: document.querySelector('#siteType [aria-checked="true"]').dataset.v,
      measuredWindFactor: Number.isFinite(wf) && wf > 0 ? wf : null,
      name: $('preset').selectedIndex > 0 && $('preset').value !== 'custom' ? PRESETS[+$('preset').value][0] : 'موقع مخصص',
    };
  }
  function siteValid(s) { return Number.isFinite(s.lat) && Number.isFinite(s.lon) && Number.isFinite(s.elev) && Math.abs(s.lat) < 66 && Math.abs(s.lon) <= 180 && s.elev > -500 && s.elev < 6000; }
  function setSiteType(v) { document.querySelectorAll('#siteType button').forEach(b => b.setAttribute('aria-checked', String(b.dataset.v === v))); }

  /* ---------------- theme ---------------- */
  const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    $('themeIcon').innerHTML = t === 'dark'
      ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
      : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
    $('themeBtn').setAttribute('aria-label', t === 'dark' ? 'التبديل إلى الوضع النهاري' : 'التبديل إلى الوضع الليلي');
    if (S.map) drawMapLayers();
    if (S.result) renderChart();
    if (S.comparison) renderCmpChart();
  }
  $('themeBtn').onclick = () => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  setTheme(prefersDark ? 'dark' : 'light');

  /* ---------------- presets & inputs ---------------- */
  const pre = $('preset');
  pre.innerHTML = '<option value="custom">موقع مخصص</option>' + PRESETS.map((p, i) => `<option value="${i}">${esc(p[0])}</option>`).join('');
  function applyPreset(i) {
    const p = PRESETS[i];
    $('lat').value = p[1]; $('lon').value = p[2]; $('elev').value = p[3]; setSiteType(p[4]);
    onSiteChange(true);
  }
  pre.onchange = () => { if (pre.value !== 'custom') applyPreset(+pre.value); };
  ['lat', 'lon'].forEach(id => $(id).addEventListener('input', () => { pre.value = 'custom'; onSiteChange(true); }));
  ['elev', 'windF'].forEach(id => $(id).addEventListener('input', () => onSiteChange(false)));
  document.querySelectorAll('#siteType button').forEach(b => b.addEventListener('click', () => { setSiteType(b.dataset.v); onSiteChange(false); }));
  $('siteType').addEventListener('keydown', e => {
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    const bs = [...document.querySelectorAll('#siteType button')], i = bs.findIndex(b => b.getAttribute('aria-checked') === 'true');
    const n = (i + (e.key === 'ArrowLeft' ? 1 : -1) + bs.length) % bs.length;   // RTL: left = next
    setSiteType(bs[n].dataset.v); bs[n].focus(); onSiteChange(false); e.preventDefault();
  });

  $('elevBtn').onclick = async () => {
    const s = readSite();
    if (!Number.isFinite(s.lat) || !Number.isFinite(s.lon)) { $('elevStatus').textContent = 'أدخل الإحداثيات أولًا'; return; }
    $('elevStatus').textContent = 'جارٍ الجلب…';
    try {
      const r = await fetch(`https://api.open-meteo.com/v1/elevation?latitude=${s.lat}&longitude=${s.lon}`);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const j = await r.json();
      $('elev').value = Math.round(j.elevation[0]);
      $('elevStatus').textContent = `${Math.round(j.elevation[0])} م (نموذج ارتفاع رقمي 90 م، Copernicus)`;
      onSiteChange(false);
    } catch (e) { $('elevStatus').textContent = 'تعذّر الجلب؛ أدخل الارتفاع يدويًا'; }
  };

  /* ---------------- resolution card ---------------- */
  const WIND_LABEL = r => r.windSource === 'cell' ? 'معادلة رياح الخلية'
    : r.windSource === 'measured' ? `معامل مقاس (${fmt(r.windFactor)})`
    : `معامل افتراضي (${fmt(r.windFactor)} ± ${r.windUncertaintyPct}%)`;
  function describe(r) {
    if (r.level === 3) return `معادلة الخلية: ${r.cell.name_ar}`;
    if (r.level === 2) return `معادلة إقليمية: ${r.region.name_ar}`;
    if (r.level === 1) return 'ناسا خام للحرارة والرطوبة + معامل رياح';
    return 'ناسا خام';
  }
  function renderResolution() {
    const s = readSite(), box = $('resolution');
    if (!Number.isFinite(s.lat) || !Number.isFinite(s.lon)) { box.innerHTML = '<span class="muted">أدخل إحداثيات الموقع.</span>'; return null; }
    let r;
    try { r = engine.resolve(s); } catch (e) { box.innerHTML = `<span class="status err">${esc(e.message)}</span>`; return null; }
    const c = Grid.centre(s.lat, s.lon);
    const vars = r.cell ? ['tmax', 'tmin', 'tdew', 'rs', 'u2'].filter(k => r.cell[k]).map(k => ({ tmax: 'العظمى', tmin: 'الصغرى', tdew: 'الندى', rs: 'الإشعاع', u2: 'الرياح' }[k])).join('، ')
      : r.region ? 'العظمى، الصغرى، الندى' : 'لا شيء';
    box.innerHTML = `
      <div class="res-top"><span class="level l${r.level}" title="مستوى التصحيح">${r.level}</span>
        <div><div class="res-desc">${esc(describe(r))}</div>
        <div class="res-meta">خلية ناسا <bdi dir="ltr">${c.lat.toFixed(2)}°N, ${c.lon.toFixed(3)}°E</bdi>${r.cell ? ' · المحطة المرجعية:' : ''}</div>${r.cell ? '<div class="res-meta res-ref">' + esc(r.cell.reference_station) + '</div>' : ''}</div></div>
      <div class="res-meta">المتغيرات المصححة: ${vars} · الرياح: ${esc(WIND_LABEL(r))}</div>
      ${r.warnings.length ? '<ul class="warn-list">' + r.warnings.map(w => `<li>${esc(w)}</li>`).join('') + '</ul>' : ''}`;
    return r;
  }

  function onSiteChange(moveMap) {
    renderResolution();
    const s = readSite();
    if (S.map && Number.isFinite(s.lat) && Number.isFinite(s.lon)) {
      placeMarker(s.lat, s.lon);
      if (moveMap) S.map.setView([s.lat, s.lon], Math.max(S.map.getZoom(), 7));
    }
  }

  /* ---------------- map ---------------- */
  // Layers: base tiles (topo / satellite) · full NASA POWER grid (canvas, redrawn on move) ·
  // regions + calibrated cells · preset sites · hover cell · selected cell + draggable marker.
  let layerGroup, gridLayer, presetLayer, hoverRect, infoBox, canvasR;
  const VIEW0 = [[32.2, 35.6], [37.4, 42.4]];          // Syria + calibrated surroundings
  const GRID_MIN_ZOOM = 5;
  function cellBounds(lat, lon) { return [[lat - Grid.dLat / 2, lon - Grid.dLon / 2], [lat + Grid.dLat / 2, lon + Grid.dLon / 2]]; }
  function cellInfo(lat, lon) {
    const c = Grid.centre(lat, lon);
    const cell = MODEL.cells.find(k => Grid.sameCell(lat, lon, k.cell_lat, k.cell_lon)) || null;
    const region = cell ? null : MODEL.regions.find(r => r.bbox && lat >= r.bbox[0] && lon >= r.bbox[1] && lat <= r.bbox[2] && lon <= r.bbox[3]) || null;
    return { c, cell, region, level: cell ? 3 : region ? 2 : 1 };
  }
  const LEVEL_TXT = i => i.level === 3 ? `معادلة الخلية: ${i.cell.name_ar}` : i.level === 2 ? `معادلة إقليمية: ${i.region.name_ar.split(' (')[0]}` : 'بلا معايرة محلية — معامل رياح فقط';
  function infoHtml(i, title) {
    return `<div class="mi-t">${esc(title)}</div><div class="mi-c"><bdi dir="ltr">${i.c.lat.toFixed(2)}°N, ${i.c.lon.toFixed(3)}°E</bdi></div>
      <div class="mi-l"><span class="level l${i.level}">${i.level}</span>${esc(LEVEL_TXT(i))}</div>`;
  }
  function mapBtn(html, title, onClick) {
    const b = L.DomUtil.create('a', 'map-btn'); b.href = '#'; b.role = 'button'; b.title = title; b.setAttribute('aria-label', title); b.innerHTML = html;
    L.DomEvent.on(b, 'click', e => { L.DomEvent.stop(e); onClick(b); });
    return b;
  }
  const ICON = {
    home: '<svg viewBox="0 0 24 24"><path d="M3 11l9-7 9 7M5 10v10h14V10"/></svg>',
    full: '<svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
    loc: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>',
  };
  function toggleFull(force) {
    const box = $('mapWrap'), on = force != null ? force : !box.classList.contains('full');
    box.classList.toggle('full', on); document.body.classList.toggle('map-open', on);
    setTimeout(() => { S.map.invalidateSize(); if (on) S.map.getContainer().focus(); }, 60);
  }
  function setScroll(on) { on ? S.map.scrollWheelZoom.enable() : S.map.scrollWheelZoom.disable(); $('mapWrap').classList.toggle('scroll-on', on); }
  function pickPoint(lat, lon, fetchElev) {
    $('lat').value = lat.toFixed(4); $('lon').value = lon.toFixed(4);
    pre.value = 'custom'; onSiteChange(false);
    if (fetchElev) $('elevBtn').click();
  }
  function initMap() {
    if (!window.L) { $('map').innerHTML = '<p class="hint" style="padding:12px">تعذّر تحميل الخريطة؛ أدخل الإحداثيات يدويًا.</p>'; return; }
    S.map = L.map('map', { zoomControl: true, attributionControl: true, scrollWheelZoom: false, minZoom: 4, maxZoom: 13, keyboard: true, zoomSnap: 0.25, zoomDelta: 0.5 });
    S.map.fitBounds(VIEW0);
    canvasR = L.canvas({ padding: 0.3 });
    const topo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}', { maxZoom: 13, attribution: 'Tiles &copy; Esri' }).addTo(S.map);
    const sat = L.layerGroup([
      L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', { maxZoom: 13, attribution: 'Imagery &copy; Esri, Maxar' }),
      L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', { maxZoom: 13 }),
    ]);
    gridLayer = L.layerGroup().addTo(S.map);
    layerGroup = L.layerGroup().addTo(S.map);
    presetLayer = L.layerGroup().addTo(S.map);
    L.control.layers({ 'طبوغرافية': topo, 'قمر صناعي': sat },
      { 'شبكة خلايا ناسا': gridLayer, 'الخلايا المعايرة والأقاليم': layerGroup, 'المواقع الجاهزة': presetLayer },
      { position: 'topright', collapsed: true }).addTo(S.map);

    // tool buttons: reset view · full screen · my location
    const Tools = L.Control.extend({ options: { position: 'topleft' }, onAdd() {
      const d = L.DomUtil.create('div', 'leaflet-bar map-tools');
      d.append(mapBtn(ICON.home, 'عرض سوريا كاملة', () => S.map.fitBounds(VIEW0)),
        mapBtn(ICON.full, 'تكبير الخريطة / إغلاق', () => toggleFull()),
        mapBtn(ICON.loc, 'موقعي الحالي', b => {
          if (!navigator.geolocation) return;
          b.classList.add('busy');
          navigator.geolocation.getCurrentPosition(p => { b.classList.remove('busy'); pickPoint(p.coords.latitude, p.coords.longitude, true); S.map.setView([p.coords.latitude, p.coords.longitude], 9); },
            () => { b.classList.remove('busy'); $('elevStatus').textContent = 'تعذّر تحديد موقعك'; }, { timeout: 8000 });
        }));
      L.DomEvent.disableClickPropagation(d); return d;
    } });
    new Tools().addTo(S.map);

    // info box (hover / selected cell)
    const Info = L.Control.extend({ options: { position: 'bottomleft' }, onAdd() {
      infoBox = L.DomUtil.create('div', 'map-info'); infoBox.setAttribute('aria-live', 'polite'); return infoBox; } });
    new Info().addTo(S.map);

    hoverRect = L.rectangle([[0, 0], [0, 0]], { renderer: canvasR, interactive: false, weight: 1.5, fillOpacity: .12, opacity: 0 }).addTo(S.map);
    drawMapLayers();
    S.map.on('moveend zoomend overlayadd', drawGrid);
    S.map.on('mousemove', e => {
      const i = cellInfo(e.latlng.lat, e.latlng.lng);
      hoverRect.setBounds(cellBounds(i.c.lat, i.c.lon)).setStyle({ opacity: .9, color: css('--ink'), fillColor: css('--ink') });
      infoBox.innerHTML = infoHtml(i, 'انقر لاختيار هذه الخلية'); infoBox.classList.add('on');
    });
    S.map.on('mouseout', () => { hoverRect.setStyle({ opacity: 0, fillOpacity: 0 }); showSelectedInfo(); setScroll(false); });
    S.map.on('mouseover', () => hoverRect.setStyle({ fillOpacity: .12 }));
    S.map.on('click', e => { setScroll(true); pickPoint(e.latlng.lat, e.latlng.lng, true); });
    S.map.on('focus', () => setScroll(true));
    S.map.on('blur', () => setScroll(false));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('mapWrap').classList.contains('full')) toggleFull(false); });
    $('mapBackdrop').addEventListener('click', () => toggleFull(false));
  }
  function drawGrid() {
    if (!gridLayer || !S.map.hasLayer(gridLayer)) return;
    gridLayer.clearLayers();
    const z = S.map.getZoom();
    if (z < GRID_MIN_ZOOM) return;
    const b = S.map.getBounds().pad(0.2), hl = Grid.dLat / 2, hn = Grid.dLon / 2;
    const s = b.getSouth(), n = b.getNorth(), w = b.getWest(), e = b.getEast();
    const opt = { renderer: canvasR, interactive: false, color: css('--grid'), weight: z >= 8 ? 1 : .8, opacity: z >= 8 ? .75 : .6 };
    const lines = [];
    for (let la = Math.ceil((s - hl) / Grid.dLat) * Grid.dLat + hl; la <= n; la += Grid.dLat) lines.push([[la, w], [la, e]]);
    for (let lo = Math.ceil((w - hn) / Grid.dLon) * Grid.dLon + hn; lo <= e; lo += Grid.dLon) lines.push([[s, lo], [n, lo]]);
    L.polyline(lines, opt).addTo(gridLayer);
  }
  function drawMapLayers() {
    if (!layerGroup) return;
    layerGroup.clearLayers(); presetLayer.clearLayers();
    const corr = css('--corr'), reg = css('--reg');
    for (const r of MODEL.regions) {
      const bb = r.bbox;
      L.rectangle([[bb[0], bb[1]], [bb[2], bb[3]]], { color: reg, weight: 1.4, dashArray: '6 4', fillColor: reg, fillOpacity: .05, interactive: false }).addTo(layerGroup);
      L.tooltip({ permanent: true, direction: 'center', className: 'region-label', interactive: false })
        .setLatLng([bb[2] - 0.22, (bb[1] + bb[3]) / 2]).setContent(esc(r.name_ar.split(' (')[0])).addTo(layerGroup);
    }
    for (const c of MODEL.cells)
      L.rectangle(cellBounds(c.cell_lat, c.cell_lon), { color: corr, weight: 1.6, fillColor: corr, fillOpacity: .14, interactive: false }).addTo(layerGroup);
    PRESETS.forEach((p, i) => {
      L.circleMarker([p[1], p[2]], { radius: 4, color: '#fff', weight: 1.5, fillColor: css('--stn'), fillOpacity: 1, bubblingMouseEvents: false })
        .bindTooltip(esc(p[0]), { direction: 'top', offset: [0, -4] })
        .on('click', () => { pre.value = String(i); applyPreset(i); setScroll(true); })
        .addTo(presetLayer);
    });
    drawGrid();
    if (S.cellRect) { S.cellRect.remove(); S.cellRect = null; }
    const s = readSite();
    if (Number.isFinite(s.lat) && Number.isFinite(s.lon)) placeMarker(s.lat, s.lon);
  }
  function showSelectedInfo() {
    if (!infoBox) return;
    const s = readSite();
    if (!Number.isFinite(s.lat) || !Number.isFinite(s.lon)) { infoBox.classList.remove('on'); return; }
    infoBox.innerHTML = infoHtml(cellInfo(s.lat, s.lon), 'الخلية المختارة'); infoBox.classList.add('on');
  }
  function placeMarker(lat, lon) {
    if (!S.map) return;
    const c = Grid.centre(lat, lon), raw = css('--raw');
    if (!S.cellRect) S.cellRect = L.rectangle(cellBounds(c.lat, c.lon), { color: raw, weight: 3, fillColor: raw, fillOpacity: .10, interactive: false }).addTo(S.map);
    else S.cellRect.setBounds(cellBounds(c.lat, c.lon)).setStyle({ color: raw, fillColor: raw });
    if (!S.marker) {
      S.marker = L.marker([lat, lon], { draggable: true, keyboard: true, title: 'اسحب لتغيير الموقع', zIndexOffset: 1000,
        icon: L.divIcon({ className: 'pin', html: '<span></span>', iconSize: [22, 22], iconAnchor: [11, 11] }) }).addTo(S.map);
      S.marker.on('drag', e => { const g = Grid.centre(e.latlng.lat, e.latlng.lng); S.cellRect.setBounds(cellBounds(g.lat, g.lon)); });
      S.marker.on('dragend', e => { const p = e.target.getLatLng(); pickPoint(p.lat, p.lng, true); });
    } else S.marker.setLatLng([lat, lon]);
    showSelectedInfo();
  }

  /* ---------------- data source tabs ---------------- */
  function tabs(ids, onSel) {
    ids.forEach(id => $(id).addEventListener('click', () => {
      ids.forEach(j => { $(j).setAttribute('aria-selected', String(j === id)); const p = $(j).getAttribute('aria-controls'); if (p) $(p).hidden = j !== id; });
      onSel && onSel(id);
    }));
  }
  tabs(['srcFetch', 'srcFile'], id => S.src = id === 'srcFetch' ? 'fetch' : 'file');
  tabs(['tbMonthly', 'tbDaily', 'tbStation']);
  tabs(['chDaily', 'chMonthly'], id => { S.chartMode = id === 'chDaily' ? 'daily' : 'monthly'; renderChart(); });

  /* dates */
  const DAY = 86400000;
  function setRange(r) {
    const last = new Date(Date.now() - 7 * DAY);
    if (r === '30') { $('end').value = iso(last); $('start').value = iso(new Date(last - 29 * DAY)); }
    else if (r === '365') { $('end').value = iso(last); $('start').value = iso(new Date(last - 364 * DAY)); }
    else { const y = r.slice(1); $('start').value = `${y}-01-01`; $('end').value = `${y}-12-31`; }
  }
  document.querySelectorAll('#rangeChips button').forEach(b => b.onclick = () => setRange(b.dataset.r));
  setRange('365');

  /* ---------------- NASA POWER ---------------- */
  async function fetchNasa(site, start, end) {
    const p = 'T2M_MAX,T2M_MIN,T2MDEW,ALLSKY_SFC_SW_DWN,WS2M,PRECTOTCORR';
    const url = `https://power.larc.nasa.gov/api/temporal/daily/point?parameters=${p}&community=AG&longitude=${site.lon}&latitude=${site.lat}` +
      `&start=${start.replaceAll('-', '')}&end=${end.replaceAll('-', '')}&format=JSON&time-standard=LST`;
    const r = await fetch(url);
    if (!r.ok) {
      let msg = 'HTTP ' + r.status;
      try { const j = await r.json(); if (j.messages || j.message) msg += ' — ' + [].concat(j.messages || j.message).join(' '); } catch (_) { /* ignore */ }
      throw new Error(msg);
    }
    const j = await r.json(), P = j.properties.parameter;
    const v = x => (x === undefined || x === null || x <= -998) ? NaN : x;
    const all = Object.keys(P.T2M_MAX).map(k => ({
      date: `${k.slice(0, 4)}-${k.slice(4, 6)}-${k.slice(6, 8)}`,
      tmax: v(P.T2M_MAX[k]), tmin: v(P.T2M_MIN[k]), tdew: v(P.T2MDEW[k]), rs: v(P.ALLSKY_SFC_SW_DWN[k]), ws2m: v(P.WS2M[k]), prec: v(P.PRECTOTCORR[k]),
    }));
    return { all, cellElev: j.geometry && j.geometry.coordinates ? j.geometry.coordinates[2] : null, lat: site.lat, lon: site.lon };
  }

  function parseNasaCsv(text) {
    const lines = text.replace(/\r/g, '').split('\n');
    let lat = NaN, lon = NaN, cellElev = null, i = 0;
    const hasHeader = lines.some(l => l.startsWith('-END HEADER-'));
    if (hasHeader) {
      for (; i < lines.length && !lines[i].startsWith('-END HEADER-'); i++) {
        const l = lines[i];
        const m = l.match(/latitude\s+([-\d.]+)\s+longitude\s+([-\d.]+)/i); if (m) { lat = +m[1]; lon = +m[2]; }
        const e = l.match(/elevation from MERRA-2.*?=\s*([-\d.]+)/i); if (e) cellElev = +e[1];
      }
      i++;
    } else {
      i = lines.findIndex(l => /^\s*YEAR\s*,/i.test(l));
      if (i < 0) throw new Error('لم يُعثر على سطر الأعمدة (YEAR,…) في الملف');
    }
    const cols = lines[i].split(',').map(s => s.trim().toUpperCase()), C = n => cols.indexOf(n);
    const need = ['T2M_MAX', 'T2M_MIN', 'T2MDEW', 'ALLSKY_SFC_SW_DWN', 'WS2M'].filter(n => C(n) < 0);
    if (C('YEAR') < 0) throw new Error('العمود YEAR غير موجود');
    if (need.length) throw new Error('أعمدة ناقصة في الملف: ' + need.join(', '));
    const val = (v, k) => { if (k < 0 || v[k] === undefined || v[k].trim() === '') return NaN; const x = +v[k]; return !Number.isFinite(x) || x <= -998 ? NaN : x; };
    const all = [];
    for (let k = i + 1; k < lines.length; k++) {
      if (!lines[k].trim()) continue;
      const v = lines[k].split(','), y = +v[C('YEAR')];
      let d;
      if (C('DOY') >= 0) d = new Date(Date.UTC(y, 0, 1) + (+v[C('DOY')] - 1) * DAY);
      else if (C('MO') >= 0 && C('DY') >= 0) d = new Date(Date.UTC(y, +v[C('MO')] - 1, +v[C('DY')]));
      else throw new Error('يلزم عمود DOY أو العمودان MO وDY');
      if (isNaN(d)) continue;
      all.push({ date: iso(d), tmax: val(v, C('T2M_MAX')), tmin: val(v, C('T2M_MIN')), tdew: val(v, C('T2MDEW')), rs: val(v, C('ALLSKY_SFC_SW_DWN')), ws2m: val(v, C('WS2M')), prec: val(v, C('PRECTOTCORR')) });
    }
    return { all, cellElev, lat, lon };
  }

  $('nasaFile').addEventListener('change', async e => {
    const f = e.target.files[0]; if (!f) return;
    try {
      S.fileDays = parseNasaCsv(await f.text());
      $('nasaFileName').textContent = `${f.name} — ${S.fileDays.all.length} يومًا`;
      if (Number.isFinite(S.fileDays.lat) && pre.value === 'custom' && !$('lat').value) { $('lat').value = S.fileDays.lat; $('lon').value = S.fileDays.lon; onSiteChange(true); }
      setStatus('');
    } catch (err) { S.fileDays = null; $('nasaFileName').textContent = f.name; setStatus('تعذّرت قراءة الملف: ' + err.message, true); }
  });

  /* ---------------- run ---------------- */
  $('runBtn').onclick = run;
  async function run() {
    const site = readSite();
    if (!siteValid(site)) { setStatus('تحقّق من خط العرض والطول والارتفاع.', true); return; }
    let data;
    $('runBtn').disabled = true;
    try {
      if (S.src === 'fetch') {
        const a = $('start').value, b = $('end').value;
        if (!a || !b || a > b) throw new Error('حدّد فترة صحيحة (من ≤ إلى).');
        if ((Date.parse(b) - Date.parse(a)) / DAY > 366 * 41) throw new Error('الفترة أطول من 40 سنة.');
        setStatus('جارٍ جلب بيانات ناسا اليومية…'); showSkeleton();
        data = await fetchNasa(site, a, b);
      } else {
        if (!S.fileDays) throw new Error('اختر ملف CSV من ناسا أولًا.');
        data = S.fileDays;
      }
    } catch (e) {
      $('runBtn').disabled = false; hideSkeleton();
      setStatus((S.src === 'fetch' ? 'تعذّر جلب بيانات ناسا: ' : '') + e.message, true); return;
    }
    const days = data.all.filter(d => [d.tmax, d.tmin, d.tdew, d.rs, d.ws2m].every(Number.isFinite));
    const dropped = data.all.length - days.length;
    if (!days.length) { $('runBtn').disabled = false; hideSkeleton(); setStatus('لا توجد أيام كاملة في البيانات.', true); return; }
    let res;
    try { res = engine.correctSeries(site, days); } catch (e) { $('runBtn').disabled = false; hideSkeleton(); setStatus(e.message, true); return; }
    const warnings = [...res.resolution.warnings];
    if (Number.isFinite(data.lat) && S.src === 'file') {
      const c = Grid.centre(data.lat, data.lon);
      if (!Grid.sameCell(site.lat, site.lon, c.lat, c.lon)) warnings.unshift(`ملف ناسا لنقطة (${data.lat}، ${data.lon}) في خلية غير خلية الموقع — تأكد من الملف`);
    }
    S.result = { site, data, res, warnings, dropped, monthly: monthlyOf(res.days), src: S.src, at: new Date() };
    $('runBtn').disabled = false; hideSkeleton();
    setStatus(`تم: ${days.length} يومًا${dropped ? ` (استُبعد ${dropped} يومًا ناقصًا)` : ''}.`);
    renderAll();
    if (S.station) compare();
    if (window.matchMedia('(max-width: 980px)').matches) $('results').scrollIntoView({ behavior: 'smooth' });
  }

  function showSkeleton() {
    $('emptyState').hidden = true; $('out').hidden = false;
    $('kpis').innerHTML = Array.from({ length: 5 }, () => '<div class="kpi"><span class="skeleton" style="height:12px;width:60%"></span><b class="skeleton" style="height:26px;margin-top:8px"></b></div>').join('');
  }
  function hideSkeleton() { if (!S.result) { $('out').hidden = true; $('emptyState').hidden = false; } }

  function monthlyOf(days) {
    const g = new Map();
    for (const d of days) { const k = d.date.slice(0, 7); if (!g.has(k)) g.set(k, []); g.get(k).push(d); }
    return [...g.entries()].map(([ym, a]) => {
      const sum = k => a.reduce((s, x) => s + x[k], 0);
      const dim = new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5, 7), 0)).getUTCDate();
      return { ym, n: a.length, complete: a.length === dim, raw: sum('et0Raw') / a.length, corr: sum('et0') / a.length, rawSum: sum('et0Raw'), corrSum: sum('et0'),
        unc: sum('unc') / a.length, tmax: sum('tmax') / a.length, tmin: sum('tmin') / a.length, rs: sum('rs') / a.length, u2: sum('u2') / a.length,
        prec: a.every(x => Number.isFinite(x.nasa.prec)) ? a.reduce((s, x) => s + x.nasa.prec, 0) : NaN };
    });
  }

  /* ---------------- render results ---------------- */
  function renderAll() {
    const R = S.result, D = R.res.days, r = R.res.resolution;
    $('emptyState').hidden = true; $('out').hidden = false;
    $('outTitle').textContent = R.site.name;
    $('outSub').textContent = `${D[0].date} → ${D[D.length - 1].date} · ${R.site.lat}°N, ${R.site.lon}°E · ${R.site.elev} م · المستوى ${r.level}: ${describe(r)} · الرياح: ${WIND_LABEL(r)}`;
    const mean = k => D.reduce((s, x) => s + x[k], 0) / D.length;
    const mr = mean('et0Raw'), mc = mean('et0');
    $('kpis').innerHTML = [
      ['', 'عدد الأيام', D.length, ''],
      ['raw', 'متوسط ET₀ ناسا الخام', fmt(mr), 'مم/يوم'],
      ['corr', 'متوسط ET₀ المصحح', fmt(mc), 'مم/يوم'],
      ['corr', 'مجموع ET₀ المصحح', fmt(D.reduce((s, x) => s + x.et0, 0), 0), 'مم'],
      ['', 'هامش عدم اليقين', '± ' + fmt(mean('unc')), 'مم/يوم'],
      ['', 'الخام عن المصحح', (mr >= mc ? '+' : '') + fmt(100 * (mr / mc - 1), 1), '%'],
    ].map(k => `<div class="kpi ${k[0]}"><span>${k[1]}</span><b>${k[2]}<small>${k[3]}</small></b></div>`).join('');
    renderMonthlyTable(); renderDailyTable(); renderChart();
  }

  function renderMonthlyTable() {
    const M = S.result.monthly;
    let h = '<thead><tr><th>الشهر</th><th>أيام</th><th>العظمى م°</th><th>الصغرى م°</th><th>الإشعاع</th><th>u₂ م/ث</th><th>ET₀ خام مم/يوم</th><th class="c">ET₀ مصحح مم/يوم</th><th class="c">± هامش</th><th class="c">مجموع مصحح مم</th><th>فرق الخام %</th></tr></thead><tbody>';
    h += M.map(m => {
      const diff = 100 * (m.raw / m.corr - 1);
      return `<tr><td class="txt">${monthLabel(m.ym)}${m.complete ? '' : ' <span class="muted">(ناقص)</span>'}</td><td>${m.n}</td><td>${fmt(m.tmax, 1)}</td><td>${fmt(m.tmin, 1)}</td><td>${fmt(m.rs, 1)}</td><td>${fmt(m.u2)}</td>` +
        `<td>${fmt(m.raw)}</td><td class="c"><b>${fmt(m.corr)}</b></td><td class="c">${fmt(m.unc)}</td><td class="c">${fmt(m.corrSum, 0)}</td><td class="${diff >= 0 ? 'pos' : 'neg'}">${diff >= 0 ? '+' : ''}${fmt(diff, 1)}</td></tr>`;
    }).join('');
    $('tblMonthly').innerHTML = h + '</tbody>';
  }

  function renderDailyTable() {
    const D = S.result.res.days;
    const cols = [['date', 'التاريخ'], ['tmaxN', 'العظمى ناسا'], ['tmax', 'العظمى', 1], ['tminN', 'الصغرى ناسا'], ['tmin', 'الصغرى', 1], ['tdewN', 'الندى ناسا'], ['tdew', 'الندى', 1],
      ['rsN', 'الإشعاع ناسا'], ['rs', 'الإشعاع', 1], ['wsN', 'الرياح ناسا'], ['u2', 'u₂', 1], ['prec', 'الهطل ناسا'], ['et0Raw', 'ET₀ خام'], ['et0', 'ET₀ مصحح', 1], ['unc', '± هامش', 1]];
    const get = (d, k) => ({ tmaxN: d.nasa.tmax, tminN: d.nasa.tmin, tdewN: d.nasa.tdew, rsN: d.nasa.rs, wsN: d.nasa.ws2m, prec: d.nasa.prec }[k] ?? d[k]);
    const head = '<thead><tr>' + cols.map(c => `<th class="${c[2] ? 'c' : ''}">${c[1]}</th>`).join('') + '</tr></thead>';
    const body = D.map(d => '<tr>' + cols.map(c => c[0] === 'date' ? `<td>${d.date}</td>` : `<td class="${c[2] ? 'c' : ''}">${fmt(get(d, c[0]), c[0] === 'et0' || c[0] === 'et0Raw' || c[0] === 'u2' || c[0] === 'wsN' || c[0] === 'unc' ? 2 : 1)}</td>`).join('') + '</tr>').join('');
    $('tblDaily').innerHTML = head + '<tbody>' + body + '</tbody>';
  }

  function chartBase(yTitle) {
    const ink = css('--muted'), grid = css('--line');
    return {
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { position: 'top', align: 'start', rtl: true, labels: { color: css('--ink'), font: { family: css('--font') }, boxWidth: 14, filter: i => !i.text.startsWith('_') } },
        tooltip: { rtl: true, textDirection: 'rtl', bodyFont: { family: css('--font') }, titleFont: { family: css('--font') },
          filter: i => !i.dataset.label.startsWith('_'),
          callbacks: { label: c => `${c.dataset.label}: ${fmt(c.parsed.y)}` } },
      },
      scales: {
        x: { ticks: { color: ink, maxTicksLimit: innerWidth < 600 ? 4 : 10, maxRotation: 0, autoSkip: true,
          callback: function (v) { const l = String(this.getLabelForValue(v)); return innerWidth < 600 && l.length === 10 ? l.slice(0, 7) : l; }, font: { family: css('--font') } }, grid: { color: grid, drawTicks: false } },
        y: { beginAtZero: true, title: { display: true, text: yTitle, color: ink, font: { family: css('--font') } }, ticks: { color: ink }, grid: { color: grid } },
      },
    };
  }

  function renderChart() {
    if (!window.Chart || !S.result) return;
    if (S.chart) S.chart.destroy();
    const corr = css('--corr'), raw = css('--raw');
    let cfg;
    if (S.chartMode === 'daily') {
      const D = S.result.res.days;
      cfg = { type: 'line', data: { labels: D.map(d => d.date), datasets: [
        { label: '_hi', data: D.map(d => d.et0 + d.unc), borderWidth: 0, pointRadius: 0, fill: '+1', backgroundColor: corr + '26' },
        { label: '_lo', data: D.map(d => Math.max(0, d.et0 - d.unc)), borderWidth: 0, pointRadius: 0, fill: false },
        { label: 'ET₀ مصحح', data: D.map(d => d.et0), borderColor: corr, backgroundColor: corr, borderWidth: 2, pointRadius: 0, tension: .2 },
        { label: 'ET₀ ناسا الخام', data: D.map(d => d.et0Raw), borderColor: raw, backgroundColor: raw, borderWidth: 1.3, pointRadius: 0, borderDash: [4, 3], tension: .2 },
      ] }, options: chartBase('مم/يوم') };
    } else {
      const M = S.result.monthly;
      cfg = { type: 'bar', data: { labels: M.map(m => monthLabel(m.ym)), datasets: [
        { label: 'ET₀ ناسا الخام (مم/شهر)', data: M.map(m => m.rawSum), backgroundColor: raw + 'b3', borderRadius: 3 },
        { label: 'ET₀ مصحح (مم/شهر)', data: M.map(m => m.corrSum), backgroundColor: corr, borderRadius: 3 },
      ] }, options: chartBase('مم/شهر') };
    }
    S.chart = new Chart($('chart'), cfg);
  }

  /* ---------------- station comparison ---------------- */
  const ST_VARS = [
    ['date', 'التاريخ', /^(date|day|تاريخ|التاريخ)/i],
    ['et0', 'ET₀ المحطة (مم/يوم)', /(et0|eto|et_0|et₀|reference|تبخر.?نتح|البخر)/i],
    ['tmax', 'العظمى م°', /(tmax|t_max|max.?temp|الحرارة.?العظمى|^العظمى)/i],
    ['tmin', 'الصغرى م°', /(tmin|t_min|min.?temp|الحرارة.?الصغرى|^الصغرى)/i],
    ['tdew', 'نقطة الندى م°', /(tdew|dew|الندى)/i],
    ['rhmax', 'الرطوبة العظمى %', /(rh.?max|max.?rh|الرطوبة.*(العظمى|الكبرى))/i],
    ['rhmin', 'الرطوبة الصغرى %', /(rh.?min|min.?rh|الرطوبة.*الصغرى)/i],
    ['rhmean', 'الرطوبة الوسطى %', /(^rh$|rh.?mean|rh.?avg|الرطوبة.*(المتوسطة|الوسطى))/i],
    ['rs', 'الإشعاع', /(^rs|rad|solar|الإشعاع)/i],
    ['sun', 'السطوع (ساعة)', /(sun|سطوع)/i],
    ['u', 'سرعة الرياح م/ث', /(^u\d*|wind|ws|الرياح)/i],
  ];

  $('tplBtn').onclick = () => {
    const csvText = 'date,tmax,tmin,rhmax,rhmin,rs_mj,u10,et0\n2024-01-15,12.6,1.5,95,48,10.0,1.8,\n2024-01-16,13.1,2.4,92,51,9.4,2.1,\n';
    download(new Blob(['\ufeff' + csvText], { type: 'text/csv;charset=utf-8' }), 'station_template.csv');
  };

  function parseDate(v) {
    if (v === null || v === undefined || v === '') return null;
    if (typeof v === 'number' && v > 20000 && v < 80000) return iso(new Date(Math.round((v - 25569) * DAY)));   // Excel serial
    const s = String(v).trim();
    let m = s.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})/);
    if (m) return `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
    m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})/);          // DD/MM/YYYY (Syrian convention)
    if (m) return `${m[3]}-${m[2].padStart(2, '0')}-${m[1].padStart(2, '0')}`;
    return null;
  }
  function parseCsvRows(text) {
    const lines = text.replace(/^\ufeff/, '').replace(/\r/g, '').split('\n').filter(l => l.trim());
    const sep = [',', ';', '\t'].map(c => [c, (lines[0].match(new RegExp(c === '\t' ? '\t' : '\\' + c, 'g')) || []).length]).sort((a, b) => b[1] - a[1])[0][0];
    return lines.map(l => l.split(sep).map(x => x.trim().replace(/^"|"$/g, '')));
  }

  $('stFile').addEventListener('change', async e => {
    const f = e.target.files[0]; if (!f) return;
    $('stFileName').textContent = f.name;
    try {
      let rows;
      if (/\.csv$/i.test(f.name)) rows = parseCsvRows(await f.text());
      else {
        if (!window.XLSX) throw new Error('مكتبة Excel غير محمّلة');
        const wb = XLSX.read(await f.arrayBuffer(), { type: 'array', cellDates: false });
        rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { header: 1, raw: true, defval: '' });
      }
      // header = first row containing text that is followed by a row containing a date
      const hi = rows.findIndex((r, i) => r.some(c => typeof c === 'string' && c.trim() !== '' && parseDate(c) === null) && rows[i + 1] && rows[i + 1].some(c => parseDate(c)));
      const headerIdx = hi < 0 ? 0 : hi;
      const header = rows[headerIdx].map(String), body = rows.slice(headerIdx + 1);
      S.station = { name: f.name, header, body };
      buildMapping(header);
      $('stMap').hidden = false; $('cmpOut').hidden = true;
      $('stFileName').textContent = `${f.name} — ${body.length} صفًا، ${header.length} عمودًا`;
    } catch (err) { S.station = null; $('stMap').hidden = true; $('stFileName').textContent = 'تعذّرت قراءة الملف: ' + err.message; }
  });

  function buildMapping(header) {
    const used = new Set();
    $('stMapGrid').innerHTML = ST_VARS.map(([k, label, re]) => {
      let guess = header.findIndex((h, i) => !used.has(i) && re.test(h.trim()));
      if (k === 'rs' && guess >= 0) { /* keep */ }
      if (guess >= 0) used.add(guess);
      const opts = '<option value="-1">—</option>' + header.map((h, i) => `<option value="${i}" ${i === guess ? 'selected' : ''}>${esc(h || 'عمود ' + (i + 1))}</option>`).join('');
      return `<div><label for="map_${k}">${label}</label><select id="map_${k}">${opts}</select></div>`;
    }).join('');
    const rsH = header.find(h => /(rs|rad|إشعاع)/i.test(h)) || '';
    $('stRsUnit').value = /w/i.test(rsH) && !/mj/i.test(rsH) ? 'w' : 'mj';
    const uH = header.find(h => /(^u\d*|wind|ws|رياح)/i.test(h)) || '';
    $('stWindH').value = /2/.test(uH) && !/10/.test(uH) ? '2' : '10';
  }

  $('cmpBtn').onclick = () => compare(true);
  function compare(userClick) {
    if (!S.station) return;
    if (!S.result) { $('cmpStatus').textContent = 'احسب ET₀ المصحح أولًا ثم قارن.'; return; }
    const idx = Object.fromEntries(ST_VARS.map(([k]) => [k, +$('map_' + k).value]));
    if (idx.date < 0) { $('cmpStatus').textContent = 'اختر عمود التاريخ.'; return; }
    const num = (row, k) => { if (idx[k] < 0) return NaN; const v = row[idx[k]]; if (v === '' || v === null || v === undefined) return NaN; const x = typeof v === 'number' ? v : parseFloat(String(v).replace(',', '.')); return Number.isFinite(x) ? x : NaN; };
    const site = S.result.site, zW = +$('stWindH').value, rsW = $('stRsUnit').value === 'w';
    const st = new Map();
    let computed = 0, given = 0;
    for (const row of S.station.body) {
      const date = parseDate(row[idx.date]); if (!date) continue;
      const o = { tmax: num(row, 'tmax'), tmin: num(row, 'tmin'), tdew: num(row, 'tdew') };
      let rs = num(row, 'rs'); if (rsW && Number.isFinite(rs)) rs *= 0.0864;
      const doy = doyOf(date), { ra, N } = Fao56.extraterrestrial(doy, site.lat);
      if (!Number.isFinite(rs) && Number.isFinite(num(row, 'sun'))) rs = (0.25 + 0.5 * Math.min(num(row, 'sun'), N) / N) * ra;
      o.rs = rs;
      const u = num(row, 'u'); o.u2 = Number.isFinite(u) ? (zW === 2 ? u : Fao56.windTo2m(u, zW)) : NaN;
      let ea = NaN;
      if ([o.tmax, o.tmin, num(row, 'rhmax'), num(row, 'rhmin')].every(Number.isFinite)) ea = Fao56.eaFromRh(o.tmax, o.tmin, num(row, 'rhmax'), num(row, 'rhmin'));
      else if (Number.isFinite(o.tdew)) ea = Fao56.es(o.tdew);
      else if ([o.tmax, o.tmin, num(row, 'rhmean')].every(Number.isFinite)) ea = Fao56.eaFromRhMean(o.tmax, o.tmin, num(row, 'rhmean'));
      if (!Number.isFinite(o.tdew) && Number.isFinite(ea) && ea > 0) o.tdew = Fao56.tdewFromEa(ea);
      o.et0 = num(row, 'et0');
      if (Number.isFinite(o.et0)) given++;
      else if ([o.tmax, o.tmin, ea, o.rs, o.u2].every(Number.isFinite) && o.tmin <= o.tmax) {
        o.et0 = Fao56.pm(o.tmax, o.tmin, ea, o.rs, o.u2, Fao56.clearSky(ra, site.elev), site.elev); computed++;
      }
      st.set(date, o);
    }
    const D = S.result.res.days.filter(d => st.has(d.date));
    if (!D.length) { $('cmpStatus').textContent = 'لا أيام مشتركة بين ملف المحطة وفترة ناسا المحسوبة.'; $('cmpOut').hidden = true; return; }
    const pairs = (stKey, rawGet, corrGet) => {
      const o = D.map(d => st.get(d.date)[stKey]);
      return { raw: agreement(o, D.map(rawGet)), corr: agreement(o, D.map(corrGet)) };
    };
    const vars = [
      ['ET₀', 'مم/يوم', pairs('et0', d => d.et0Raw, d => d.et0)],
      ['العظمى', 'م°', pairs('tmax', d => d.nasa.tmax, d => d.tmax)],
      ['الصغرى', 'م°', pairs('tmin', d => d.nasa.tmin, d => d.tmin)],
      ['نقطة الندى', 'م°', pairs('tdew', d => d.nasa.tdew, d => d.tdew)],
      ['الإشعاع', 'MJ/م²', pairs('rs', d => d.nasa.rs, d => d.rs)],
      ['الرياح u₂', 'م/ث', pairs('u2', d => d.nasa.ws2m, d => d.u2)],
    ].filter(v => v[2].raw.n >= 3);
    // monthly ET0
    const mg = new Map();
    for (const d of D) { const s = st.get(d.date); if (!Number.isFinite(s.et0)) continue; const k = d.date.slice(0, 7); if (!mg.has(k)) mg.set(k, []); mg.get(k).push([s.et0, d.et0Raw, d.et0]); }
    const monthly = [...mg.entries()].map(([ym, a]) => ({ ym, n: a.length, st: a.reduce((s, x) => s + x[0], 0) / a.length, raw: a.reduce((s, x) => s + x[1], 0) / a.length, corr: a.reduce((s, x) => s + x[2], 0) / a.length }));
    S.comparison = { vars, monthly, n: D.length, computed, given, st, D, file: S.station.name };
    $('cmpStatus').textContent = `${D.length} يومًا مشتركًا · ET₀ المحطة: ${given} من الملف، ${computed} محسوب من المدخلات`;
    renderComparison();
    if (userClick) $('cmpOut').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function renderComparison() {
    const C = S.comparison; $('cmpOut').hidden = false;
    const et = C.vars.find(v => v[0] === 'ET₀');
    $('cmpKpis').innerHTML = et ? [
      ['stn', 'متوسط ET₀ المحطة', fmt(et[2].raw.mean_obs), 'مم/يوم'],
      ['raw', 'انحياز ناسا الخام', (et[2].raw.bias_pct >= 0 ? '+' : '') + fmt(et[2].raw.bias_pct, 1), '%'],
      ['corr', 'انحياز المصحح', (et[2].corr.bias_pct >= 0 ? '+' : '') + fmt(et[2].corr.bias_pct, 1), '%'],
      ['raw', 'RMSE الخام', fmt(et[2].raw.RMSE), 'مم/يوم'],
      ['corr', 'RMSE المصحح', fmt(et[2].corr.RMSE), 'مم/يوم'],
    ].map(k => `<div class="kpi ${k[0]}"><span>${k[1]}</span><b>${k[2]}<small>${k[3]}</small></b></div>`).join('')
      : '<p class="hint">لا يتوفر ET₀ للمحطة (لا عمود ET₀ ولا مدخلات كافية لحسابه)؛ تُعرض مقارنة المدخلات فقط.</p>';
    let h = '<thead><tr><th>المتغير</th><th>البيانات</th><th>n</th><th>متوسط المحطة</th><th>متوسط ناسا</th><th>MBE</th><th>RMSE</th><th>الانحياز %</th><th>r</th><th>NSE</th><th>KGE</th></tr></thead><tbody>';
    for (const [name, unit, p] of C.vars) {
      for (const [lab, m, cls] of [['ناسا الخام', p.raw, 'group'], ['مصحح', p.corr, '']]) {
        h += `<tr class="${cls}">${cls ? `<td class="txt" rowspan="2"><b>${name}</b> <span class="muted">${unit}</span></td>` : ''}<td class="txt ${lab === 'مصحح' ? 'c' : ''}">${lab}</td><td>${m.n}</td><td>${fmt(m.mean_obs)}</td><td>${fmt(m.mean_sim)}</td>` +
          `<td>${fmt(m.MBE)}</td><td class="${lab === 'مصحح' ? 'c' : ''}">${fmt(m.RMSE)}</td><td>${fmt(m.bias_pct, 1)}</td><td>${fmt(m.r, 3)}</td><td>${fmt(m.NSE, 3)}</td><td>${fmt(m.KGE, 3)}</td></tr>`;
      }
    }
    $('tblMetrics').innerHTML = h + '</tbody>';
    let mh = '<thead><tr><th>الشهر</th><th>أيام</th><th>ET₀ المحطة</th><th>ET₀ خام</th><th>خطأ الخام %</th><th class="c">ET₀ مصحح</th><th class="c">خطأ المصحح %</th></tr></thead><tbody>';
    mh += C.monthly.map(m => { const er = 100 * (m.raw / m.st - 1), ec = 100 * (m.corr / m.st - 1);
      return `<tr><td class="txt">${monthLabel(m.ym)}</td><td>${m.n}</td><td>${fmt(m.st)}</td><td>${fmt(m.raw)}</td><td class="${er >= 0 ? 'pos' : 'neg'}">${fmt(er, 1)}</td><td class="c">${fmt(m.corr)}</td><td class="c">${fmt(ec, 1)}</td></tr>`; }).join('');
    $('tblCmpMonthly').innerHTML = mh + '</tbody>';
    renderCmpChart();
  }

  function renderCmpChart() {
    if (!window.Chart || !S.comparison) return;
    if (S.cmpChart) S.cmpChart.destroy();
    const M = S.comparison.monthly;
    if (!M.length) return;
    S.cmpChart = new Chart($('cmpChart'), { type: 'line', data: { labels: M.map(m => monthLabel(m.ym)), datasets: [
      { label: 'المحطة', data: M.map(m => m.st), borderColor: css('--stn'), backgroundColor: css('--stn'), borderWidth: 2.2, pointRadius: 3 },
      { label: 'ناسا الخام', data: M.map(m => m.raw), borderColor: css('--raw'), backgroundColor: css('--raw'), borderWidth: 1.5, borderDash: [4, 3], pointRadius: 2 },
      { label: 'مصحح', data: M.map(m => m.corr), borderColor: css('--corr'), backgroundColor: css('--corr'), borderWidth: 2.2, pointRadius: 3 },
    ] }, options: chartBase('ET₀ مم/يوم (متوسط شهري)') });
  }

  /* ---------------- Excel export ---------------- */
  function download(blob, name) {
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
  }
  const r3 = v => Number.isFinite(v) ? Math.round(v * 1000) / 1000 : null;

  $('xlsBtn').onclick = () => {
    if (!S.result) return;
    if (!window.XLSX) { toast('تعذّر تحميل مكتبة Excel؛ تحقق من الاتصال.'); return; }
    const R = S.result, r = R.res.resolution, wb = XLSX.utils.book_new();
    wb.Workbook = { Views: [{ RTL: true }] };
    const info = [
      ['تصحيح بيانات NASA POWER — ET₀ المصحح (FAO-56)'], [],
      ['الموقع', R.site.name], ['خط العرض', R.site.lat], ['خط الطول', R.site.lon], ['الارتفاع (م)', R.site.elev],
      ['نوع الموقع', { protected: 'محمي', ordinary: 'عادي', exposed: 'مكشوف' }[R.site.siteType]],
      ['معامل رياح مقاس', R.site.measuredWindFactor ?? '—'],
      ['مستوى التصحيح', r.level], ['الوصف', describe(r)], ['مصدر الرياح', WIND_LABEL(r)],
      ['خلية ناسا', (() => { const c = Grid.centre(R.site.lat, R.site.lon); return `${c.lat}, ${c.lon}`; })()],
      ['ارتفاع خلية ناسا (م)', R.data.cellElev ?? '—'],
      ['الفترة', `${R.res.days[0].date} → ${R.res.days[R.res.days.length - 1].date}`], ['عدد الأيام', R.res.days.length], ['أيام ناقصة مستبعدة', R.dropped],
      ['مصدر بيانات ناسا', R.src === 'fetch' ? 'NASA POWER API (community AG, LST)' : 'ملف CSV مرفوع'],
      ['ملف المعاملات', `${MODEL.source} — ${MODEL.generated}`], ['تاريخ الحساب', R.at.toISOString().slice(0, 16).replace('T', ' ')], [],
      ['تنبيهات'], ...R.warnings.map(w => ['', w]), [],
      ['ملاحظة', 'الهطل من ناسا غير مصحح ويُعرض للاطلاع فقط.'],
    ];
    const ws0 = XLSX.utils.aoa_to_sheet(info); ws0['!cols'] = [{ wch: 22 }, { wch: 80 }];
    XLSX.utils.book_append_sheet(wb, ws0, 'معلومات');
    const dh = ['date', 'T2M_MAX', 'T2M_MIN', 'T2MDEW', 'ALLSKY_SFC_SW_DWN', 'WS2M', 'PRECTOTCORR', 'tmax_corr', 'tmin_corr', 'tdew_corr', 'rs_corr', 'u2_corr', 'et0_raw', 'et0_corr', 'et0_unc', 'et0_low', 'et0_high', 'level'];
    const daily = [dh, ...R.res.days.map(d => [d.date, d.nasa.tmax, d.nasa.tmin, d.nasa.tdew, d.nasa.rs, d.nasa.ws2m, r3(d.nasa.prec), r3(d.tmax), r3(d.tmin), r3(d.tdew), r3(d.rs), r3(d.u2), r3(d.et0Raw), r3(d.et0), r3(d.unc), r3(Math.max(0, d.et0 - d.unc)), r3(d.et0 + d.unc), d.level])];
    const ws1 = XLSX.utils.aoa_to_sheet(daily); ws1['!cols'] = dh.map((_, i) => ({ wch: i ? 11 : 12 }));
    XLSX.utils.book_append_sheet(wb, ws1, 'يومي');
    const mh = ['month', 'days', 'complete', 'tmax_corr', 'tmin_corr', 'rs_corr', 'u2_corr', 'et0_raw_mean', 'et0_corr_mean', 'et0_unc_mean', 'et0_raw_sum', 'et0_corr_sum', 'raw_vs_corr_%', 'nasa_rain_sum'];
    const monthly = [mh, ...R.monthly.map(m => [m.ym, m.n, m.complete ? 'نعم' : 'لا', r3(m.tmax), r3(m.tmin), r3(m.rs), r3(m.u2), r3(m.raw), r3(m.corr), r3(m.unc), r3(m.rawSum), r3(m.corrSum), r3(100 * (m.raw / m.corr - 1)), r3(m.prec)])];
    XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(monthly), 'شهري');
    if (S.comparison) {
      const C = S.comparison;
      const mt = [['variable', 'data', 'n', 'mean_obs', 'mean_sim', 'MBE', 'MAE', 'RMSE', 'nRMSE_%', 'bias_%', 'r', 'R2', 'NSE', 'd', 'dr', 'KGE']];
      for (const [name, , p] of C.vars) for (const [lab, m] of [['NASA raw', p.raw], ['corrected', p.corr]])
        mt.push([name, lab, m.n, r3(m.mean_obs), r3(m.mean_sim), r3(m.MBE), r3(m.MAE), r3(m.RMSE), r3(m.nRMSE_mean), r3(m.bias_pct), r3(m.r), r3(m.R2), r3(m.NSE), r3(m.d), r3(m.dr), r3(m.KGE)]);
      mt.push([], ['ملف المحطة', C.file], ['أيام مشتركة', C.n], ['ET₀ المحطة من الملف', C.given], ['ET₀ المحطة محسوب', C.computed]);
      XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(mt), 'مؤشرات الدقة');
      const pr = [['date', 'st_tmax', 'st_tmin', 'st_tdew', 'st_rs', 'st_u2', 'st_et0', 'nasa_et0_raw', 'et0_corr']];
      for (const d of C.D) { const s = C.st.get(d.date); pr.push([d.date, r3(s.tmax), r3(s.tmin), r3(s.tdew), r3(s.rs), r3(s.u2), r3(s.et0), r3(d.et0Raw), r3(d.et0)]); }
      XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(pr), 'أزواج المحطة');
      XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([['month', 'days', 'st_et0', 'raw_et0', 'corr_et0', 'raw_err_%', 'corr_err_%'],
        ...C.monthly.map(m => [m.ym, m.n, r3(m.st), r3(m.raw), r3(m.corr), r3(100 * (m.raw / m.st - 1)), r3(100 * (m.corr / m.st - 1))])]), 'مقارنة شهرية');
    }
    const safe = s => s.replace(/[^\p{L}\p{N}_-]+/gu, '_').replace(/^_|_$/g, '');
    const name = `ET0_corrected_${safe(R.site.name)}_${R.res.days[0].date}_${R.res.days[R.res.days.length - 1].date}.xlsx`;
    const buf = XLSX.write(wb, { bookType: 'xlsx', type: 'array' });
    download(new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), name);
    toast('تم إنشاء ملف Excel: ' + name);
  };

  /* ---------------- init ---------------- */
  $('modelInfo').textContent = `ملف المعاملات: ${MODEL.cells.length} خلية مرجعية، ${MODEL.regions.length} إقليم · ${MODEL.source} · إصدار ${MODEL.generated}. الحساب كله يجري في متصفحك؛ لا تُرسل ملفاتك إلى أي خادم.`;
  initMap();
  pre.value = '0'; applyPreset(0);
  window.__app = S;   // for QA
})();
