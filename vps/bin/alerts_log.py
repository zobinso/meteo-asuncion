#!/usr/bin/env python3
"""Журнал тревог: ничего не исчезает, а стареет. Пишет /var/www/meteo/alerts.json.
Ветер (станции DMH, от 50 км/ч): active - превышение было не более 45 минут назад, recent - до 4 часов, потом archived (хранится 30 дней).
Предупреждения DMH: active до 10 ч после выпуска, recent до 24 ч, потом archived (7 дней)."""
import json, time, pathlib, datetime as dt

WWW = pathlib.Path("/var/www/meteo")
STATE = pathlib.Path("/var/meteo/data/alerts_state.json")
HIST = pathlib.Path("/var/meteo/data/avisos/hist.jsonl")
KMH = 50
WIND_ACTIVE_S = 45 * 60
WIND_RECENT_S = 4 * 3600
KEEP_WIND_S = 30 * 86400
KEEP_DMH_S = 7 * 86400


def load(p, d):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except Exception:
        return d


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(s):
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return dt.datetime.strptime(s, f).timestamp()
        except Exception:
            pass
    return None


def wind_status(now, last):
    a = now - last
    return "active" if a <= WIND_ACTIVE_S else ("recent" if a <= WIND_RECENT_S else "archived")


def update_wind(st, now):
    recs = st.setdefault("wind", [])
    j = load(WWW / "now.json", {})
    for s in j.get("stations", []):
        w = s.get("w")
        t = parse_utc(s.get("utc") or "")
        if w is None or t is None or now - t > 5400:
            continue
        kmh = w * 3.6
        if kmh < KMH:
            continue
        cur = None
        for r in reversed(recs):
            if r["id"] == s["id"] and now - r["last"] <= WIND_RECENT_S:
                cur = r; break
        if cur is None:
            cur = {"id": s["id"], "name": s.get("nombre") or "", "city": s.get("ciudad") or "", "lat": s.get("lat"), "lon": s.get("lon"),
                   "start": t, "peak": kmh, "peak_t": t, "last": t}
            recs.append(cur)
        if t >= cur["last"]:
            cur["last"] = t
        if kmh > cur["peak"]:
            cur["peak"], cur["peak_t"] = kmh, t
    st["wind"] = [r for r in recs if now - r["last"] <= KEEP_WIND_S]


def dmh_records(now):
    out, seen = [], set()
    items = []
    if HIST.exists():
        for ln in HIST.read_text().splitlines()[-400:]:
            try:
                items.append(json.loads(ln))
            except Exception:
                pass
    items += load(WWW / "avisos.json", {}).get("avisos", [])
    for a in items:
        key = (a.get("fecha"), a.get("hora"))
        if key in seen:
            continue
        seen.add(key)
        t = parse_utc(a.get("emision_utc") or "")
        if t is None:
            try:
                t = dt.datetime.strptime(a["fecha"] + " " + a["hora"], "%d/%m/%Y %H:%M:%S").replace(tzinfo=dt.timezone(dt.timedelta(hours=-3))).timestamp()
            except Exception:
                continue
        age = now - t
        if age > KEEP_DMH_S:
            continue
        stt = "active" if age <= 10 * 3600 else ("recent" if age <= 24 * 3600 else "archived")
        dep = (a.get("deps_text") or "").split("-->")[0].strip().rstrip(".")
        out.append({"fenomeno": a.get("fenomeno"), "resumen": a.get("resumen"), "zona": a.get("zona"), "deps_text": dep, "deps": a.get("deps", []),
                    "fecha": a.get("fecha"), "hora": a.get("hora"), "emision_utc": iso(t), "status": stt})
    out.sort(key=lambda r: r["emision_utc"], reverse=True)
    return out


def main():
    now = time.time()
    st = load(STATE, {})
    update_wind(st, now)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp"); tmp.write_text(json.dumps(st)); tmp.replace(STATE)
    wind = []
    for r in sorted(st["wind"], key=lambda r: -r["last"]):
        wind.append({"id": r["id"], "name": r["name"], "city": r["city"], "lat": r["lat"], "lon": r["lon"], "start_utc": iso(r["start"]),
                     "last_utc": iso(r["last"]), "peak_kmh": round(r["peak"]), "peak_utc": iso(r["peak_t"]), "status": wind_status(now, r["last"])})
    out = {"updated_utc": iso(now), "rules": {"wind_kmh": KMH, "active_min": 45, "recent_h": 4}, "wind": wind, "dmh": dmh_records(now)}
    o = WWW / "alerts.json"; tmp2 = o.with_suffix(".tmp"); tmp2.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"))); tmp2.replace(o)
    print("ok wind", len(wind), "active", sum(1 for w in wind if w["status"] == "active"), "dmh", len(out["dmh"]))


if __name__ == "__main__":
    main()
