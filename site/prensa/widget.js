/* Clima Paraguay — river widget for press sites (047-independent, observations only).
   Usage: <div id="cp-rio"></div><script src="https://climaparaguay.org/prensa/widget.js" data-target="cp-rio" data-lang="es|en"></script> */
(function(){
  var s = document.currentScript || {};
  var target = s.getAttribute('data-target') || 'cp-rio';
  var lang = s.getAttribute('data-lang') || 'es';
  var el = document.getElementById(target);
  if (!el) return;
  var T = lang === 'en'
    ? {t:'Paraguay River at Asunción', now:'now', src:'Source: DMH', more:'Full river page', updated:'updated'}
    : {t:'Río Paraguay en Asunción', now:'ahora', src:'Fuente: DMH', more:'Página completa del río', updated:'actualizado'};
  el.style.cssText = 'font:14px/1.4 -apple-system,"Segoe UI",Roboto,sans-serif;background:#121a28;color:#e8eef7;border:1px solid #223047;border-radius:12px;padding:12px 14px;max-width:340px';
  function col(v){ return v>=8 ? '#ff5a5f' : v>=5.5 ? '#ffa43a' : v>=4.5 ? '#f0d046' : '#4aa3ff'; }
  fetch('https://climaparaguay.org/river.json?t=' + Date.now()).then(function(r){return r.json()}).then(function(j){
    var a = j.asuncion, v = a.level;
    el.innerHTML = '<b>' + T.t + '</b><br><span style="font-size:22px;color:' + col(v) + '">' +
      v.toFixed(2).replace('.', ',') + ' m</span> <span style="color:#8c9ab0">(' + T.now + ' ' + a.date + ')</span><br>' +
      '<span style="color:#8c9ab0;font-size:12px">' + T.src + ' · ' + T.updated + ' ' + (j.updated_utc||'').slice(11,16) + ' UTC · ' +
      '<a href="https://climaparaguay.org/' + (lang==='en'?'en/paraguay-river/':'rio-paraguay/') + '" style="color:#5cc8ff">' + T.more + '</a></span>';
  }).catch(function(){ el.textContent = 'climaparaguay.org'; });
})();
