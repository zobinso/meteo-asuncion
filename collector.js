// Сбор DMH (10-мин станции). Выполняется на странице https://www.meteorologia.gov.py/emas/
if (window.meteoTimer) clearInterval(window.meteoTimer);
const open = () => new Promise((res, rej) => { const q = indexedDB.open('meteo_collector', 1); q.onupgradeneeded = () => q.result.createObjectStore('obs', {keyPath: ['utc','station']}); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
window.meteoCollect = async () => {
  const r = await fetch('/emas/data.json?' + Date.now()).then(r => r.json());
  const db = await open(), tx = db.transaction('obs', 'readwrite'), st = tx.objectStore('obs');
  for (const [code, s] of Object.entries(r.estaciones)) {
    const m = s.metadatos || {}, o = s.ultima_observacion || {}, utc = (o.fecha || {}).utc;
    if (!utc) continue;
    const v = k => (o[k] || {}).valor;
    st.put({utc, station: code, name: m.nombre, city: m.ciudad, lat: m.latitud, lon: m.longitud, temp: v('temperatura_aire'), hum: v('humedad_relativa'), p: v('presion_qfe'), rain: v('precipitacion'), wdir: v('direccion_viento'), wms: v('velocidad_viento')});
  }
  await new Promise((res, rej) => { tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
  const n = await new Promise(res => { const q = db.transaction('obs').objectStore('obs').count(); q.onsuccess = () => res(q.result); });
  window.meteoLast = new Date().toISOString(); document.title = 'СБОР ДАННЫХ — не закрывать (' + n + ')';
  return n;
};
// выгрузка всей накопленной базы в CSV (падает в «Загрузки»)
window.meteoExport = async () => {
  const db = await open();
  const rows = await new Promise(res => { const q = db.transaction('obs').objectStore('obs').getAll(); q.onsuccess = () => res(q.result); });
  const cols = ['utc','station','name','city','lat','lon','temp','hum','p','rain','wdir','wms'];
  const csv = [cols.join(','), ...rows.map(r => cols.map(c => '"' + String(r[c] ?? '').replace(/"/g,'""') + '"').join(','))].join('\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([csv], {type:'text/csv'})); a.download = 'meteo_dmh_' + new Date().toISOString().slice(0,16).replace(/[:T]/g,'-') + '.csv'; document.body.appendChild(a); a.click(); a.remove();
  return rows.length;
};
window.meteoTimer = setInterval(() => window.meteoCollect().catch(e => console.log(String(e))), 5*60*1000);
await window.meteoCollect();
