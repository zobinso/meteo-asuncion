#!/usr/bin/env python3
"""Сетка прогноза модели для карты: облачность, осадки, порывы ветра.
Источник: Open-Meteo (ECMWF IFS 0.25), сетка 0.5 градуса над Парагваем и севером Аргентины.
Результат: /var/www/meteo/grid.json (целые числа, по часам, 72 часа вперёд).
"""
import json, sys, time, pathlib, datetime as dt
import urllib.request, urllib.parse

OUT = pathlib.Path("/var/www/meteo/grid.json")
LAT0, LAT1, LON0, LON1, STEP = -16.5, -30.5, -64.0, -52.0, 0.5
HOURS = 72
BATCH = 100

ny = int(round((LAT0 - LAT1) / STEP)) + 1
nx = int(round((LON1 - LON0) / STEP)) + 1
lats = [round(LAT0 - i * STEP, 2) for i in range(ny)]
lons = [round(LON0 + j * STEP, 2) for j in range(nx)]
pts = [(la, lo) for la in lats for lo in lons]


def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print("retry", k, type(e).__name__, str(e)[:80], flush=True)
            time.sleep(8 * (k + 1))
    return None


def main():
    now = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    start = now.strftime("%Y-%m-%dT%H:00")
    cloud, rain, gust, cape = None, None, None, None
    times = None
    for b in range(0, len(pts), BATCH):
        part = pts[b:b + BATCH]
        q = {
            "latitude": ",".join(str(a) for a, _ in part),
            "longitude": ",".join(str(o) for _, o in part),
            "hourly": "cloud_cover,precipitation,wind_gusts_10m,cape",
            "forecast_days": 4, "timezone": "UTC", "models": "ecmwf_ifs025",
            "wind_speed_unit": "kmh",
        }
        j = get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))
        if j is None:
            print("ОШИБКА: пакет", b, "не получен, старый файл остаётся"); sys.exit(1)
        if isinstance(j, dict):
            j = [j]
        if times is None:
            allt = j[0]["hourly"]["time"]
            i0 = allt.index(start) if start in allt else 0
            times = allt[i0:i0 + HOURS]
            n = len(times)
            cloud = [[0] * len(pts) for _ in range(n)]
            rain = [[0] * len(pts) for _ in range(n)]
            gust = [[0] * len(pts) for _ in range(n)]
            cape = [[0] * len(pts) for _ in range(n)]
        for k, item in enumerate(j):
            h = item["hourly"]
            for t in range(len(times)):
                idx = i0 + t
                c = h["cloud_cover"][idx]; p = h["precipitation"][idx]; g = h["wind_gusts_10m"][idx]
                cloud[t][b + k] = int(round(c)) if c is not None else 0
                rain[t][b + k] = min(250, int(round((p or 0) * 10)))
                gust[t][b + k] = min(250, int(round(g or 0)))
                cp = (h.get("cape") or [None] * 999)[idx]
                cape[t][b + k] = min(600, int(round((cp or 0) / 10)))
        print("пакет", b // BATCH + 1, "из", (len(pts) + BATCH - 1) // BATCH, flush=True)
        time.sleep(2)
    out = {
        "updated": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "model": "ecmwf_ifs025", "lat0": LAT0, "lon0": LON0, "step": STEP, "ny": ny, "nx": nx,
        "times": [t + ":00Z" if len(t) == 16 else t for t in times],
        "cloud": cloud, "rain": rain, "gust": gust, "cape": cape,
    }
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, separators=(",", ":")))
    tmp.replace(OUT)
    print("готово:", OUT, OUT.stat().st_size, "байт,", len(times), "часов")


if __name__ == "__main__":
    main()
