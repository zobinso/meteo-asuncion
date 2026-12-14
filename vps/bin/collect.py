#!/usr/bin/env python3
"""Сборщик открытых погодных данных (общие функции для collect_live.py). Только стандартная библиотека."""
import csv, datetime as dt, gzip, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path("/var/meteo/data")

def get(url, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "meteo-asuncion-research"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                print("  не получилось:", url[:90], "->", e)
                return None
            time.sleep(5 * (i + 1))

DMH_URL = "https://www.meteorologia.gov.py/emas/data.json"
DMH_CSV = "dmh_observations.csv"
DMH_COLS = ["utc", "station", "name", "city", "lat", "lon", "temp_c", "humidity", "p_station_hpa",
            "p_sea_hpa", "rain_mm", "wind_dir", "wind_ms"]

def add_dmh(raw):
    """Дописывает новые замеры станций метеослужбы в CSV."""
    path = ROOT / DMH_CSV
    seen = set()
    if path.exists():
        with path.open(newline="", encoding="utf-8") as f:
            seen = {(r["utc"], r["station"]) for r in csv.DictReader(f)}
    rows = []
    for code, s in json.loads(raw)["estaciones"].items():
        m, o = s.get("metadatos") or {}, s.get("ultima_observacion") or {}
        utc = (o.get("fecha") or {}).get("utc")
        if not utc or (utc, code) in seen:
            continue
        v = lambda k: (o.get(k) or {}).get("valor")
        rows.append([utc, code, m.get("nombre"), m.get("ciudad"), m.get("latitud"), m.get("longitud"),
                     v("temperatura_aire"), v("humedad_relativa"), v("presion_qfe"), v("presion_qnh"),
                     v("precipitacion"), v("direccion_viento"), v("velocidad_viento")])
    fresh_file = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if fresh_file:
            w.writerow(DMH_COLS)
        w.writerows(rows)
    print("  станции метеослужбы: новых замеров", len(rows))
