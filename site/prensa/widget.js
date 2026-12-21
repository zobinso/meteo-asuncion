/* Clima Paraguay — embeddable widget for press/other sites. Observations + our server forecast only.
   Usage:
   <div id="cp-w"></div>
   <script src="https://climaparaguay.org/prensa/widget.js"
     data-target="cp-w" data-lang="es|en" data-city="asuncion"
     data-items="rio,temp,rain,wind,fc3,alerts" data-w="300" data-h="250"></script>
   Backward compatible: without data-items/data-city shows the river widget (as before). */
(function () {
  var s = document.currentScript || {};
  var get = function (k, d) { return s.getAttribute('data-' + k) || d; };
  var target = get('target', 'cp-rio');
  var lang = get('lang', 'es') === 'en' ? 'en' : 'es';
  var city = get('city', 'asuncion');
  var items = (get('items', 'rio') || 'rio').split(',').map(function (x) { return x.trim(); }).filter(Boolean);
  var W = parseInt(get('w', '0'), 10) || 0;
  var H = parseInt(get('h', '0'), 10) || 0;
  var el = document.getElementById(target);
  if (!el) return;
  var B = 'https://climaparaguay.org';
  var T = lang === 'en'
    ? { rio: 'Paraguay River · Asunción', temp: 'Temperature', rain: 'Rain', wind: 'Wind', fc3: 'Next 3 days', alerts: 'DMH warnings', now: 'now', today: 'today', src: 'Source', more: 'climaparaguay.org', updated: 'updated', noalert: 'No active DMH warnings', kmh: 'km/h', mm: 'mm', prob: 'rain' }
    : { rio: 'Río Paraguay · Asunción', temp: 'Temperatura', rain: 'Lluvia', wind: 'Viento', fc3: 'Próximos 3 días', alerts: 'Avisos DMH', now: 'ahora', today: 'hoy', src: 'Fuente', more: 'climaparaguay.org', updated: 'actualizado', noalert: 'Sin avisos vigentes de la DMH', kmh: 'km/h', mm: 'mm', prob: 'lluvia' };
  var WC = { es: ['despejado', 'algo nublado', 'nublado', 'niebla', 'llovizna', 'lluvia', 'aguacero', 'tormenta'], en: ['clear', 'partly cloudy', 'overcast', 'fog', 'drizzle', 'rain', 'heavy rain', 'storm'] };
  function wcode(c) { var i = c >= 95 ? 7 : c >= 85 ? 6 : c >= 80 ? 5 : c >= 71 ? 4 : c >= 61 ? 5 : c >= 51 ? 4 : c >= 45 ? 3 : c >= 3 ? 2 : c >= 1 ? 1 : 0; return (WC[lang] || WC.es)[i]; }
  function col(v) { return v >= 8 ? '#ff5a5f' : v >= 5.5 ? '#ffa43a' : v >= 4.5 ? '#f0d046' : '#4aa3ff'; }
  function fm(v) { return (lang === 'es' ? v.toFixed(2).replace('.', ',') : v.toFixed(2)); }
  el.style.cssText = 'font:14px/1.45 -apple-system,"Segoe UI",Roboto,sans-serif;background:#121a28;color:#e8eef7;border:1px solid #223047;border-radius:12px;padding:12px 14px;' +
    (W ? 'width:' + W + 'px;max-width:100%;' : 'max-width:340px;') + (H ? 'min-height:' + H + 'px;' : '');
  el.innerHTML = '<span style="color:#8c9ab0">climaparaguay.org…</span>';

  function render(rj, fc, av, cname) {
    var h = '', cur = fc && fc.current, dl = fc && fc.daily, hr = fc && fc.hourly;
    var nowH = new Date();
    var hi = 0;
    if (hr) { for (var i = 0; i < hr.time.length; i++) { var t = new Date(hr.time[i]); if (t <= nowH) hi = i; else break; } }
    if (items.indexOf('rio') >= 0 && rj && rj.asuncion) {
      var a = rj.asuncion, v = a.level;
      h += '<div style="margin-bottom:6px"><b>' + T.rio + '</b><br><span style="font-size:24px;font-weight:700;color:' + col(v) + '">' + fm(v) + ' m</span> <span style="color:#8c9ab0;font-size:12px">(' + T.now + ' ' + a.date + (a.delta_cm ? ', ' + (a.delta_cm > 0 ? '▲+' : '▼') + Math.round(a.delta_cm) + ' cm' : '') + ')</span></div>';
    }
    if (cur) {
      if (items.indexOf('temp') >= 0) h += '<div><b>' + T.temp + ':</b> ' + Math.round(cur.temperature_2m) + ' °C <span style="color:#8c9ab0">(' + wcode(cur.weather_code) + ')</span></div>';
      if (items.indexOf('rain') >= 0) { var pp = hr ? (hr.precipitation_probability[hi] || 0) : 0, mm = dl ? (dl.precipitation_sum[0] || 0) : 0; h += '<div><b>' + T.rain + ':</b> ' + pp + '% ' + T.prob + (mm ? ', ' + (lang === 'es' ? mm.toFixed(1).replace('.', ',') : mm.toFixed(1)) + ' ' + T.mm + ' ' + T.today : '') + '</div>'; }
      if (items.indexOf('wind') >= 0) h += '<div><b>' + T.wind + ':</b> ' + Math.round(cur.wind_speed_10m) + ' ' + T.kmh + (cur.wind_gusts_10m ? ' · ' + Math.round(cur.wind_gusts_10m) + ' ' + T.kmh : '') + '</div>';
    }
    if (items.indexOf('fc3') >= 0 && dl) {
      h += '<div style="margin-top:6px"><b>' + T.fc3 + ' (' + (cname || city) + ')</b><br>';
      for (var d = 0; d < Math.min(3, dl.time.length); d++) {
        var dd = new Date(dl.time[d] + 'T12:00:00');
        var wd = lang === 'es' ? ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'][dd.getDay()] : ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'][dd.getDay()];
        h += '<span style="display:inline-block;margin-right:10px"><b>' + wd + '</b> ' + Math.round(dl.temperature_2m_min[d]) + '–' + Math.round(dl.temperature_2m_max[d]) + '° ' + (dl.precipitation_probability_max[d] || 0) + '%</span>';
      }
      h += '</div>';
    }
    if (items.indexOf('alerts') >= 0 && av) {
      var n = (av.avisos || []).length;
      h += '<div style="margin-top:6px;color:' + (n ? '#ff8a8e' : '#8c9ab0') + '"><b>' + T.alerts + ':</b> ' + (n ? n : T.noalert) + '</div>';
    }
    h += '<div style="margin-top:8px;color:#8c9ab0;font-size:11px">' + T.src + ': DMH · Open-Meteo/ECMWF · ' + T.updated + ' ' + ((rj && rj.updated_utc) || '').slice(11, 16) + ' UTC · <a href="' + B + (lang === 'en' ? '/en/' : '/') + '" style="color:#5cc8ff">' + T.more + '</a></div>';
    el.innerHTML = h;
  }

  var p = [];
  if (items.indexOf('rio') >= 0) p.push(fetch(B + '/river.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  else p.push(Promise.resolve(null));
  var needFc = items.some(function (x) { return x !== 'rio' && x !== 'alerts'; });
  if (needFc) {
    p.push(fetch(B + '/fc/index.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
    p.push(fetch(B + '/fc/' + encodeURIComponent(city) + '.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  } else { p.push(Promise.resolve(null)); p.push(Promise.resolve(null)); }
  if (items.indexOf('alerts') >= 0) p.push(fetch(B + '/avisos.json?t=' + Date.now()).then(function (r) { return r.json(); }).catch(function () { return null; }));
  else p.push(Promise.resolve(null));
  Promise.all(p).then(function (r) {
    var cname = city;
    if (r[1] && r[1].cities) { for (var i = 0; i < r[1].cities.length; i++) if (r[1].cities[i].slug === city) { cname = r[1].cities[i].name; break; } }
    render(r[0], r[2], r[3], cname);
  }).catch(function () { el.textContent = 'climaparaguay.org'; });
})();
