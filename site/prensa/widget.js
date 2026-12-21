/* Clima Paraguay — embeddable WEATHER widget (per city), layout-aware formats.
   Usage:
   <div id="cp-w"></div>
   <script src="https://climaparaguay.org/prensa/widget.js"
     data-target="cp-w" data-lang="es|en" data-city="asuncion"
     data-items="rain,wind,alerts,rio,fc" data-layout="box|compact|wide|tall|river"
     data-fc="4" data-w="300" data-h="250"></script>
   Always: original weather icon + temperature + wind arrow + rain + alerts.
   "fc" adds a day strip (data-fc days; default per layout: box 4, compact 2, wide 6, tall 12, river 2).
   "rio" adds a compact river line ONLY if the city has a DMH gauge.
   Whole widget links to the city page. Legacy (no data-layout): river widget for Asunción. */
(function () {
  var s = document.currentScript || {};
  var get = function (k, d) { return s.getAttribute('data-' + k) || d; };
  var target = get('target', 'cp-rio');
  var lang = get('lang', 'es') === 'en' ? 'en' : 'es';
  var city = get('city', '');
  var legacy = !s.getAttribute('data-layout') && !s.getAttribute('data-city');
  var layout = get('layout', legacy ? 'river' : 'box');
  if (legacy) city = 'asuncion';
  var items = legacy ? ['rio'] : (get('items', 'rain,wind,alerts,rio,fc') || 'rain,wind,alerts,rio,fc').split(',').map(function (x) { return x.trim(); }).filter(Boolean);
  if (legacy) items = ['rio'];
  var FCDEF = { box: 4, compact: 2, wide: 6, tall: 12, river: 2 };
  var fcN = parseInt(get('fc', '0'), 10) || FCDEF[layout] || 4;
  var W = parseInt(get('w', '0'), 10) || 0;
  var H = parseInt(get('h', '0'), 10) || 0;
  var el = document.getElementById(target);
  if (!el) return;
  var B = 'https://climaparaguay.org';
  var T = lang === 'en'
    ? { rain: 'Rain', wind: 'Wind', alerts: 'DMH warnings', today: 'today', tomorrow: 'Tomorrow', src: 'Source', updated: 'updated', noalert: 'No active warnings', kmh: 'km/h', mm: 'mm', rio: 'River', rec: 'record' }
    : { rain: 'Lluvia', wind: 'Viento', alerts: 'Avisos DMH', today: 'hoy', tomorrow: 'Mañana', src: 'Fuente', updated: 'actualizado', noalert: 'Sin avisos vigentes', kmh: 'km/h', mm: 'mm', rio: 'Río', rec: 'récord' };
  var WC = { es: ['despejado', 'algo nublado', 'nublado', 'niebla', 'llovizna', 'lluvia', 'aguacero', 'tormenta'], en: ['clear', 'partly cloudy', 'overcast', 'fog', 'drizzle', 'rain', 'heavy rain', 'storm'] };
  function wcode(c) { var i = c >= 95 ? 7 : c >= 85 ? 6 : c >= 80 ? 5 : c >= 71 ? 4 : c >= 61 ? 5 : c >= 51 ? 4 : c >= 45 ? 3 : c >= 3 ? 2 : c >= 1 ? 1 : 0; return (WC[lang] || WC.es)[i]; }
  /* --- original site icons (1:1 from index.html) --- */
  function wk(c) { if (c === 46) return 'mist'; if (c === 0) return 'clear'; if (c <= 2) return 'part'; if (c === 3) return 'cloud'; if (c === 45 || c === 48) return 'fog'; if (c >= 51 && c <= 57) return 'dri'; if (c >= 61 && c <= 67) return 'rain'; if (c >= 71 && c <= 77 || c === 85 || c === 86) return 'snow'; if (c >= 80 && c <= 82) return 'show'; if (c >= 95) return 'storm'; return 'cloud'; }
  var CL = 'M14 34h20a8 8 0 0 0 1.2-15.9A10.5 10.5 0 0 0 15.4 16.5 9 9 0 0 0 14 34z';
  var _u = 0;
  function SV(x, sz) { var u = 'w' + (++_u) + Math.floor(Math.random() * 1e6); var d = '<defs><linearGradient id="' + u + 'w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c7d2e3"/></linearGradient><linearGradient id="' + u + 'g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d3dbe8"/><stop offset="1" stop-color="#8f9db3"/></linearGradient><linearGradient id="' + u + 'd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#aab6c9"/><stop offset="1" stop-color="#5f6e86"/></linearGradient><linearGradient id="' + u + 's" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe27a"/><stop offset="1" stop-color="#ffaa2b"/></linearGradient></defs>'; return '<svg viewBox="0 0 48 48" width="' + (sz || 44) + '" height="' + (sz || 44) + '">' + d + x.replace(/#GW/g, '#' + u + 'w').replace(/#GG/g, '#' + u + 'g').replace(/#GD/g, '#' + u + 'd').replace(/#GS/g, '#' + u + 's') + '</svg>'; }
  function cld(col, tr) { var f = col === '#6f7e96' ? 'url(#GD)' : (col === '#7b8aa3' || col === '#8393ab') ? 'url(#GG)' : 'url(#GW)'; return '<path transform="' + (tr || '') + '" d="' + CL + '" fill="' + f + '"/>'; }
  function sunG(cx, cy, r, k) { var o = '<g stroke="#ffc83d" stroke-width="' + (2.6 * k) + '" stroke-linecap="round">', a; for (var i = 0; i < 8; i++) { a = i * Math.PI / 4; o += '<path d="M' + (cx + Math.cos(a) * (r + 4 * k)).toFixed(1) + ' ' + (cy + Math.sin(a) * (r + 4 * k)).toFixed(1) + 'L' + (cx + Math.cos(a) * (r + 8 * k)).toFixed(1) + ' ' + (cy + Math.sin(a) * (r + 8 * k)).toFixed(1) + '"/>'; } return o + '</g><circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="url(#GS)"/>'; }
  function moonG(cx, cy, k) { return '<path transform="translate(' + cx + ' ' + cy + ') scale(' + k + ')" d="M6 -14A14 14 0 1 0 14 8A11 11 0 0 1 6 -14z" fill="#f4efd6"/>'; }
  function DN(c) { return (c === 51 || c === 53 || c === 56 || c === 61 || c === 66 || c === 80) ? 2 : (c === 65 || c === 67 || c === 82) ? 4 : 3; }
  function drops(n, col, y, xs) { var o = '<g stroke="' + (col || '#62c3ff') + '" stroke-width="3.4" stroke-linecap="round">'; xs = xs || (n === 2 ? [19, 29] : n >= 4 ? [13, 21, 29, 37] : [15, 24, 33]); xs.forEach(function (x) { o += '<path d="M' + x + ' ' + y + 'l-2.6 7"/>'; }); return o + '</g>'; }
  function bolt() { return '<path d="M27 29l-8 11h6l-3 8 11-12h-6l3-7z" fill="#ffc83d"/>'; }
  function ic(code, day, sz) {
    var k = wk(code), x;
    if (k === 'clear') x = day ? sunG(24, 24, 8.5, 1.2) : moonG(24, 25, 1.25);
    else if (k === 'part') x = (day ? sunG(17, 17, 6.5, .9) : moonG(16, 17, .9)) + cld('#cfd9e8', 'translate(3 6)');
    else if (k === 'cloud') x = cld('#a9b8cd', 'translate(0 3)');
    else if (k === 'fog' || k === 'mist') x = '<g stroke="#a9b8cd" stroke-width="3.4" stroke-linecap="round"><path d="M10 14h26M7 22h30M11 30h28M9 38h20"/></g>';
    else if (k === 'snow') x = cld('#a9b8cd', 'translate(0 -4)') + '<g fill="#fff"><circle cx="15" cy="40" r="2.3"/><circle cx="24" cy="44" r="2.3"/><circle cx="33" cy="40" r="2.3"/></g>';
    else if (k === 'storm') x = cld('#6f7e96', 'translate(0 -7)') + bolt() + drops(2, '#4fb8ff', 34, code >= 96 ? [10, 14.5, 34.5, 39] : [13, 36]);
    else if (k === 'dri') x = cld('#a9b8cd', 'translate(0 -3)') + drops(DN(code), '#4fb8ff', 37);
    else if (k === 'show') x = (day ? sunG(14, 13, 5, .7) : moonG(14, 13, .7)) + cld('#8393ab', 'translate(3 -2)') + drops(DN(code), '#4fb8ff', 38);
    else x = cld('#7b8aa3', 'translate(0 -4)') + drops(DN(code), '#4fb8ff', 34);
    return SV(x, sz);
  }
  function windArrow(deg) {
    return '<svg viewBox="0 0 24 24" width="14" height="14" style="transform:rotate(' + Math.round(deg || 0) + 'deg);flex:none"><circle cx="12" cy="12" r="10.5" fill="none" stroke="#3a4a63" stroke-width="1.6"/><path d="M12 5.5l3.2 7h-6.4z" fill="#5cc8ff"/><path d="M12 18.5v-4" stroke="#5cc8ff" stroke-width="1.8" stroke-linecap="round"/></svg>';
  }
  function norm(s) { return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z ]/g, '').trim(); }
  function fm(v) { return lang === 'es' ? v.toFixed(2).replace('.', ',') : v.toFixed(2); }
  function rcol(lv, hm, isAsu, th) {
    if (isAsu && th) { if (lv >= th.red) return '#ff5a5f'; if (lv >= th.critical) return '#ffa43a'; if (lv >= th.yellow) return '#f0d046'; return '#4aa3ff'; }
    var p = hm ? lv / hm : 0;
    return p >= 1 ? '#ff5a5f' : p >= 0.9 ? '#ffa43a' : '#4aa3ff';
  }
  function wdName(d, lang) { var dd = new Date(d + 'T12:00:00'); return lang === 'es' ? ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'][dd.getDay()] : ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][dd.getDay()]; }
  el.style.cssText = 'display:block;font:14px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif;background:#121a28;color:#e8eef7;border:1px solid #223047;border-radius:12px;padding:12px 14px;' +
    (W ? 'width:' + W + 'px;max-width:100%;' : 'max-width:340px;') + (H ? 'height:' + H + 'px;overflow:hidden;' : '');
  el.innerHTML = '<span style="color:#8c9ab0">climaparaguay.org…</span>';

  function render(idx, fc, rj, av, cname) {
    var cur = fc && fc.current, dl = fc && fc.daily, hr = fc && fc.hourly;
    var nowH = Date.now() + (fc && fc.utc_offset_seconds != null ? fc.utc_offset_seconds : -10800) * 1000;
    var hi = 0;
    if (hr) { for (var i = 0; i < hr.time.length; i++) { if (Date.parse(hr.time[i] + ':00Z') <= nowH) hi = i; else break; } }
    var link = B + (lang === 'en' ? '/en/weather/' : '/clima/') + (city || 'asuncion') + '/';
    var hasWind = items.indexOf('wind') >= 0, hasRain = items.indexOf('rain') >= 0, hasAlerts = items.indexOf('alerts') >= 0, hasRio = items.indexOf('rio') >= 0, hasFc = items.indexOf('fc') >= 0 || items.indexOf('fc3') >= 0;

    var head = '';
    if (cur) head = '<div style="display:flex;align-items:center;gap:10px"><span style="flex:none">' + ic(cur.weather_code, cur.is_day, layout === 'wide' || layout === 'compact' || layout === 'river' ? 38 : 44) + '</span>' +
      '<span style="flex:1;min-width:0"><b style="font-size:15px">' + (cname || city) + '</b><br><span style="font-size:' + (layout === 'wide' ? 22 : 26) + 'px;font-weight:700">' + Math.round(cur.temperature_2m) + '°C</span> <span style="color:#8c9ab0;font-size:12.5px">' + wcode(cur.weather_code) + '</span></span></div>';
    else head = '<div><b>' + (cname || city) + '</b></div>';
    var wind = (cur && hasWind) ? '<span style="display:inline-flex;align-items:center;gap:5px">' + windArrow(cur.wind_direction_10m) + Math.round(cur.wind_speed_10m) + ' ' + T.kmh + (cur.wind_gusts_10m ? '·' + Math.round(cur.wind_gusts_10m) : '') + '</span>' : '';
    var rain = (cur && hasRain) ? '<span><b>' + T.rain + ':</b> ' + (hr ? (hr.precipitation_probability[hi] || 0) : 0) + '%' + (dl && dl.precipitation_sum[0] ? ' · ' + (lang === 'es' ? dl.precipitation_sum[0].toFixed(1).replace('.', ',') : dl.precipitation_sum[0].toFixed(1)) + ' ' + T.mm + ' ' + T.today : '') + '</span>' : '';
    var meta = [wind, rain].filter(Boolean).join(' &nbsp;·&nbsp; ');
    var al = '';
    if (hasAlerts && av) { var n = (av.avisos || []).length; al = '<span style="color:' + (n ? '#ff8a8e' : '#3ecf8e') + ';font-weight:600;font-size:12.5px">' + (n ? '⚠ ' + T.alerts + ': ' + n : '✓ ' + T.noalert) + '</span>'; }
    var rio = '';
    if (hasRio && rj) {
      var st = null, nc = norm(cname || city);
      (rj.stations || []).forEach(function (x) { if (!st && (norm(x.name) === nc || norm(x.name).indexOf(nc) >= 0 || nc.indexOf(norm(x.name)) >= 0)) st = x; });
      if (!st && rj.asuncion && (city === 'asuncion' || nc === 'asuncion')) { st = rj.asuncion; st.name = 'Asunción'; }
      if (st && st.level != null) {
        var isAsu = /asunci/.test(norm(st.name));
        var c = rcol(st.level, st.hist_max, isAsu, rj.thresholds), dc = Math.round(st.delta_cm || 0);
        rio = '<span style="color:#8c9ab0"><b>' + T.rio + ':</b> <span style="color:' + c + ';font-weight:700">' + fm(st.level) + ' m</span> <span style="color:' + c + '">' + (dc > 0 ? '▲+' : dc < 0 ? '▼' : '') + (dc ? Math.abs(dc) + ' cm' : '') + '</span> <span style="font-size:11.5px">' + st.date + (st.hist_max ? ' · ' + T.rec + ' ' + fm(st.hist_max) : '') + '</span></span>';
      }
    }
    function dayChip(d, small) {
      if (!dl || d >= dl.time.length) return '';
      return '<span style="display:inline-flex;align-items:center;gap:5px;' + (small ? 'font-size:12px' : '') + '">' + ic(dl.weather_code[d], 1, small ? 22 : 30) + '<b>' + wdName(dl.time[d], lang) + '</b> ' + Math.round(dl.temperature_2m_min[d]) + '–' + Math.round(dl.temperature_2m_max[d]) + '°' + (dl.precipitation_probability_max[d] ? ' <span style="color:#5cc8ff">' + dl.precipitation_probability_max[d] + '%</span>' : '') + '</span>';
    }
    var fcHtml = '';
    if (hasFc && dl) {
      if (layout === 'tall') {
        fcHtml = '<div style="margin-top:8px;border-top:1px solid #223047;padding-top:6px">';
        for (var d = 1; d <= Math.min(fcN, dl.time.length - 1); d++) fcHtml += '<div style="display:flex;align-items:center;gap:8px;padding:3px 0;border-bottom:1px solid #1a2334">' + ic(dl.weather_code[d], 1, 24) + '<b style="width:34px">' + wdName(dl.time[d], lang) + '</b><span style="flex:1">' + Math.round(dl.temperature_2m_min[d]) + '–' + Math.round(dl.temperature_2m_max[d]) + '°</span>' + (dl.precipitation_probability_max[d] ? '<span style="color:#5cc8ff;font-size:12px">' + dl.precipitation_probability_max[d] + '%</span>' : '') + '</div>';
        fcHtml += '</div>';
      } else if (layout === 'wide') {
        fcHtml = '<span style="display:inline-flex;gap:10px;flex-wrap:nowrap;overflow:hidden">';
        for (var d2 = 1; d2 <= Math.min(fcN, dl.time.length - 1); d2++) fcHtml += dayChip(d2, true);
        fcHtml += '</span>';
      } else {
        fcHtml = '<div style="margin-top:6px;display:flex;gap:10px;flex-wrap:wrap">';
        var start = (layout === 'compact' || layout === 'river') ? 1 : 1;
        for (var d3 = start; d3 < Math.min(start + fcN, dl.time.length); d3++) fcHtml += dayChip(d3, layout === 'compact' || layout === 'river');
        fcHtml += '</div>';
      }
    }
    var tomorrow = '';
    if ((layout === 'compact' || layout === 'river') && dl && dl.time.length > 1) {
      tomorrow = '<div style="border-left:1px solid #223047;padding-left:10px;flex:none"><div style="color:#8c9ab0;font-size:11px;font-weight:600">' + T.tomorrow + '</div>' + dayChip(1, true) + '</div>';
    }
    var src = '<div style="margin-top:8px;color:#8c9ab0;font-size:11px">' + T.src + ': DMH · Open-Meteo/ECMWF · ' + T.updated + ' ' + ((rj && rj.updated_utc) || '').slice(11, 16) + (rj && rj.updated_utc ? ' UTC' : '') + ' · <span style="color:#5cc8ff">climaparaguay.org ›</span></div>';

    var body = '';
    if (layout === 'wide') {
      body = '<div style="display:flex;gap:14px;align-items:center"><div style="flex:none">' + head + '<div style="margin-top:2px;font-size:12.5px">' + meta + '</div></div>' +
        '<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:4px;align-items:flex-end">' + fcHtml + '<div>' + al + (rio ? ' · ' + rio : '') + '</div></div></div>' + src;
    } else if (layout === 'compact' || layout === 'river') {
      body = '<div style="display:flex;gap:10px;align-items:flex-start"><div style="flex:1;min-width:0">' + head + '<div style="margin-top:2px;font-size:12.5px">' + meta + '</div><div style="margin-top:4px">' + al + (rio ? '<div style="margin-top:3px">' + rio + '</div>' : '') + '</div></div>' + tomorrow + '</div>' + src;
    } else if (layout === 'tall') {
      body = head + '<div style="margin-top:6px;font-size:13px">' + meta + '</div><div style="margin-top:4px">' + al + '</div>' + (rio ? '<div style="margin-top:4px">' + rio + '</div>' : '') + fcHtml + src;
    } else { /* box */
      body = head + '<div style="margin-top:6px;font-size:12.5px">' + meta + '</div><div style="margin-top:4px;display:flex;gap:10px;flex-wrap:wrap;align-items:center">' + al + rio + '</div>' + fcHtml + src;
    }
    el.innerHTML = '<a href="' + link + '" style="color:inherit;text-decoration:none;display:block">' + body + '</a>';
  }

  var p = [];
  p.push(fetch(B + '/fc/index.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  p.push(fetch(B + '/fc/' + encodeURIComponent(city || 'asuncion') + '.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  p.push(fetch(B + '/river.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  p.push(fetch(B + '/avisos.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  Promise.all(p).then(function (r) {
    var cname = city || 'asuncion';
    if (r[0] && r[0].cities) { for (var i = 0; i < r[0].cities.length; i++) if (r[0].cities[i].slug === (city || 'asuncion')) { cname = r[0].cities[i].name; break; } }
    render(r[0], r[1], r[2], r[3], cname);
  }).catch(function () { el.textContent = 'climaparaguay.org'; });
})();
