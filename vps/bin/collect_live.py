#!/usr/bin/env python3
"""Сборщик на VPS. Только стандартная библиотека.
  collect_live.py dmh|aviation|smn|watchdog
Данные: /var/meteo/data/..., статус: /var/www/meteo/status.json"""
import datetime as dt, json, os, pathlib, sys, time, urllib.request, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
DATA = pathlib.Path("/var/meteo/data"); WWW = pathlib.Path("/var/www/meteo")
now = dt.datetime.now(dt.timezone.utc)

def get(url, tries=3, timeout=60):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "meteo-asuncion-research"}), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1: print("fail", url[:80], e); return None
            time.sleep(4 * (i + 1))

def touch_status(key, ok, note=""):
    WWW.mkdir(parents=True, exist_ok=True)
    p = WWW / "status.json"
    try: s = json.loads(p.read_text())
    except Exception: s = {}
    s.setdefault("sources", {})[key] = {"last_ok_utc": now.isoformat(timespec="seconds") if ok else s.get("sources", {}).get(key, {}).get("last_ok_utc"), "ok": ok, "note": note}
    s["updated_utc"] = now.isoformat(timespec="seconds")
    p.write_text(json.dumps(s, ensure_ascii=False, indent=1))

def dmh():
    import collect  # код из репозитория
    collect.ROOT = DATA
    collect.DMH_CSV = "dmh_live/" + now.strftime("%Y-%m-%d") + ".csv"
    body = collect.get(collect.DMH_URL)
    note = ""
    if body:
        collect.add_dmh(body)
        try:  # сколько станций живых: нет данных ≠ спокойно
            d = json.loads(body); live = []; dead = []
            for c, st in d["estaciones"].items():
                f = ((st.get("ultima_observacion") or {}).get("fecha") or {}).get("utc")
                age = (now - dt.datetime.fromisoformat(f.replace("+0000", "+00:00"))).total_seconds() / 3600 if f else 1e9
                (live if age <= 2 else dead).append(c)
            note = f"станций живых {len(live)} из {len(live) + len(dead)}"
            (WWW).mkdir(parents=True, exist_ok=True)
            (WWW / "stations_live.json").write_text(json.dumps({"updated_utc": now.isoformat(timespec="seconds"), "live": sorted(live), "dead": sorted(dead)}))
            rows = []  # публичный срез «погода сейчас» для сайта
            for c in sorted(live):
                st = d["estaciones"][c]; m = st.get("metadatos") or {}; o = st.get("ultima_observacion") or {}
                v = lambda k: (o.get(k) or {}).get("valor")
                rows.append({"id": c, "nombre": m.get("nombre"), "ciudad": m.get("ciudad"), "lat": m.get("latitud"), "lon": m.get("longitud"),
                             "t": v("temperatura_aire"), "h": v("humedad_relativa"), "p": v("presion_qnh"), "wd": v("direccion_viento"), "w": v("velocidad_viento"),
                             "utc": (o.get("fecha") or {}).get("utc")})
            (WWW / "now.json").write_text(json.dumps({"updated_utc": now.isoformat(timespec="seconds"), "stations": rows}, ensure_ascii=False))
        except Exception as e:
            note = f"разбор не удался: {e}"
    touch_status("dmh", bool(body), note)

def aviation():
    ids = "SGAS,SGES,SARF,SARE,SARP,SARI,SGME,SGEN,SGCO"
    body = get("https://aviationweather.gov/api/data/metar?format=raw&hours=2&ids=" + ids)
    if body:
        out = DATA / "metar_live" / (now.strftime("%Y-%m-%d") + ".txt"); out.parent.mkdir(parents=True, exist_ok=True)
        seen = set(out.read_text().splitlines()) if out.exists() else set()
        new = [l for l in body.decode().splitlines() if l.strip() and l not in seen]
        if new: out.open("a").write("\n".join(new) + "\n")
    touch_status("aviation", bool(body))

def smn():
    ok = False
    for i in range(1, 4):
        d = (now - dt.timedelta(days=i)).astimezone(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y%m%d")
        f = DATA / "smn" / f"datohorario{d}.txt"
        if f.exists(): ok = True; continue
        b = get(f"https://ssl.smn.gob.ar/dpd/descarga_opendata.php?file=observaciones/datohorario{d}.txt")
        if b and b"FECHA" in b[:400]: f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b); ok = True
    touch_status("smn", ok)

def watchdog():
    p = WWW / "status.json"; stale = []
    try:
        s = json.loads(p.read_text())
        for k, v in s.get("sources", {}).items():
            t = v.get("last_ok_utc")
            lim = 60 if k == "smn" else 20
            if not t or (now - dt.datetime.fromisoformat(t)).total_seconds() > lim * 60 * (3 if k == "smn" else 1): stale.append(k)
    except Exception: stale = ["status.json"]
    hc = os.environ.get("HC_URL")
    if hc and not stale: get(hc, tries=1, timeout=15)
    if stale and os.environ.get("TG_TOKEN"):
        msg = "meteo: сбор молчит: " + ", ".join(stale)
        get(f"https://api.telegram.org/bot{os.environ['TG_TOKEN']}/sendMessage?" + urllib.parse.urlencode({"chat_id": os.environ.get("TG_CHAT", ""), "text": msg}), tries=1)

if __name__ == "__main__":
    {"dmh": dmh, "aviation": aviation, "smn": smn, "watchdog": watchdog}[sys.argv[1]]()
