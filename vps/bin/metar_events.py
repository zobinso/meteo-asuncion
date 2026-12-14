#!/usr/bin/env python3
"""METAR-история (Iowa Mesonet) -> таблица бурь + климатология для «тихого» прогноза.
Докачивает недостающие годы (можно перезапускать). Событие: ветер/порыв >=32 kt или гроза при >=25 kt;
часы подряд (разрыв <=3 ч) сливаются в одно событие. Всё в UTC.
Пишет: /var/meteo/data/events/events_<ST>.csv, events_all.csv, /var/meteo/data/models/clim_sgas.json"""
import csv, re, json, time, pathlib, datetime as dt, collections, urllib.request
DATA = pathlib.Path("/var/meteo/data")
HIST, EV, MOD = DATA / "metar_history", DATA / "events", DATA / "models"
STATIONS = ["SGAS", "SGES", "SARF", "SARE", "SARP", "SARI"]
URL = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={st}&data=sknt&data=metar&data=wxcodes"
       "&year1={y}&month1=1&day1=1&year2={y2}&month2=1&day2=1&tz=Etc%2FUTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3&report_type=4")
G = re.compile(r"\b(?:\d{3}|VRB)(\d{2,3})G(\d{2,3})KT")
W = re.compile(r"\b(?:\d{3}|VRB)(\d{2,3})KT")

def fetch(st, y):
    f = HIST / f"{st}_{y}.csv"
    if f.exists() and y < dt.datetime.now(dt.timezone.utc).year: return
    for i in range(4):
        try:
            req = urllib.request.Request(URL.format(st=st, y=y, y2=y + 1), headers={"User-Agent": "meteo-research"})
            with urllib.request.urlopen(req, timeout=120) as r: body = r.read()
            f.write_bytes(body); print("ok", f.name, len(body), flush=True); return
        except Exception as e:
            print("retry", st, y, type(e).__name__, flush=True); time.sleep(5 * (i + 1))
    print("FAIL", st, y, flush=True)

def load(st):
    rows = []
    for f in sorted(HIST.glob(f"{st}_*.csv")):
        lines = [l for l in open(f, encoding="utf-8", errors="ignore") if not l.startswith("#")]
        for r in csv.DictReader(lines):
            try: t = dt.datetime.strptime(r["valid"], "%Y-%m-%d %H:%M")
            except Exception: continue
            m = r.get("metar", "") or ""
            g, w = G.search(m), W.search(m)
            sk = r.get("sknt", "M")
            wind = int(w.group(1)) if w else (int(float(sk)) if sk not in ("M", "") else 0)
            gust = int(g.group(2)) if g else 0
            ts = bool(re.search(r"(^|\s)[+-]?(TS|TSRA|TSGR)", r.get("wxcodes", "") or "") or re.search(r"\sTS", m))
            rows.append((t, max(wind, gust), ts))
    rows.sort(); return rows

def events(rows):
    ev, cur = [], None
    for t, mx, ts in rows:
        if not (mx >= 32 or (ts and mx >= 25)): continue
        if cur and (t - cur["end"]) <= dt.timedelta(hours=3):
            cur["end"] = t; cur["max_kt"] = max(cur["max_kt"], mx); cur["ts"] |= ts
        else:
            if cur: ev.append(cur)
            cur = {"start": t, "end": t, "max_kt": mx, "ts": ts}
    if cur: ev.append(cur)
    return ev

def clim(rows, ev):
    hours, starts, seen = collections.Counter(), collections.Counter(), set()
    for t, *_ in rows:
        k = (t.year, t.month, t.day, t.hour)
        if t.year <= 2022 and k not in seen: seen.add(k); hours[(t.month, t.hour)] += 1
    for e in ev:
        if e["start"].year <= 2022: starts[(e["start"].month, e["start"].hour)] += 1
    rate = {k: starts[k] / hours[k] for k in hours if hours[k] >= 20}
    p = {f"{m}-{h}": round(min(1.0, sum(rate.get((m, (h + j) % 24), 0) for j in range(3))), 5) for m in range(1, 13) for h in range(24)}
    (MOD / "clim_sgas.json").write_text(json.dumps({"model": "clim_v1", "station": "SGAS", "train_years": "1995-2022",
        "note": "доля 3-часовых окон с событием по месяцу и часу UTC; без наблюдений текущего дня", "p3h": p}))

if __name__ == "__main__":
    for d in (HIST, EV, MOD): d.mkdir(parents=True, exist_ok=True)
    now_y = dt.datetime.now(dt.timezone.utc).year
    for st in STATIONS:
        for y in range(1995, now_y + 1): fetch(st, y); time.sleep(0.4)
    allw = csv.writer(open(EV / "events_all.csv", "w", newline=""))
    allw.writerow(["station", "start_utc", "end_utc", "max_kt", "max_kmh", "thunder"])
    for st in STATIONS:
        rows = load(st); ev = events(rows)
        with open(EV / f"events_{st}.csv", "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["station", "start_utc", "end_utc", "max_kt", "max_kmh", "thunder"])
            for e in ev:
                rec = [st, e["start"], e["end"], e["max_kt"], round(e["max_kt"] * 1.852), int(e["ts"])]
                w.writerow(rec); allw.writerow(rec)
        by = collections.Counter(e["start"].year for e in ev)
        print(st, "строк", len(rows), "событий", len(ev), "последние годы", {y: by.get(y, 0) for y in range(now_y - 3, now_y + 1)}, flush=True)
        if st == "SGAS": clim(rows, ev)
    print("ГОТОВО", flush=True)
