#!/usr/bin/env python3
"""Разовая историческая загрузка. Можно прерывать и запускать снова: готовое пропускается.
  backfill.py smn [ГГГГММДД_с] [ГГГГММДД_по]   почасовые наблюдения SMN Аргентины (с 2018)
  backfill.py openmeteo [год_с] [год_по]       реанализ по точкам из points.json (давление, порывы, осадки)
Данные: $METEO_DATA (по умолчанию /var/meteo/data)."""
import os, sys, json, time, datetime as dt, urllib.request, urllib.parse, urllib.error, pathlib
from concurrent.futures import ThreadPoolExecutor

DATA = pathlib.Path(os.environ.get("METEO_DATA", "/var/meteo/data"))
UA = {"User-Agent": "meteo-asuncion/1.0 (non-commercial storm warning research)"}

def get(url, tries=4, timeout=60):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None

def smn(a=None, b=None):
    d0 = dt.datetime.strptime(a or "20180101", "%Y%m%d").date()
    d1 = dt.datetime.strptime(b, "%Y%m%d").date() if b else dt.date.today() - dt.timedelta(days=1)
    out = DATA / "smn"; out.mkdir(parents=True, exist_ok=True)
    days = [d0 + dt.timedelta(days=i) for i in range((d1 - d0).days + 1)]
    todo = [d for d in days if not (out / f"datohorario{d:%Y%m%d}.txt").exists()]
    todo.reverse()  # сначала свежие
    print(f"smn: дней {len(days)}, осталось {len(todo)}", flush=True)
    def one(d):
        s = f"{d:%Y%m%d}"
        r = get(f"https://ssl.smn.gob.ar/dpd/descarga_opendata.php?file=observaciones/datohorario{s}.txt")
        if r and len(r) > 5000 and b"no existe" not in r[:300].lower():
            (out / f"datohorario{s}.txt").write_bytes(r); return 1
        return 0
    ok = 0
    with ThreadPoolExecutor(4) as ex:
        for i, r in enumerate(ex.map(one, todo), 1):
            ok += r
            if i % 100 == 0 or i == 1: print(f"  {i}/{len(todo)} получено {ok}", flush=True)
    print(f"smn: получено {ok} из {len(todo)}")

def openmeteo(y0=None, y1=None):
    pts = json.loads((pathlib.Path(__file__).resolve().parents[1] / "points.json").read_text())
    y0 = int(y0 or 2018); y1 = int(y1 or dt.date.today().year)
    out = DATA / "reanalysis"; out.mkdir(parents=True, exist_ok=True)
    hv = "temperature_2m,dew_point_2m,pressure_msl,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation,cloud_cover"
    for p in pts:
        for y in range(y0, y1 + 1):
            f = out / f"{p['id']}_{y}.csv"
            end = min(dt.date(y, 12, 31), dt.date.today() - dt.timedelta(days=6))
            if f.exists() or end < dt.date(y, 1, 1): continue
            q = dict(latitude=p["lat"], longitude=p["lon"], start_date=f"{y}-01-01", end_date=str(end),
                     hourly=hv, timezone="UTC", wind_speed_unit="kmh", format="csv")
            r = get("https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(q), timeout=120)
            if r and b"time" in r[:300]:
                f.write_bytes(r); print("ok", f.name, len(r), flush=True)
            else:
                print("нет", f.name, flush=True)
            time.sleep(1.2)

if __name__ == "__main__":
    {"smn": smn, "openmeteo": openmeteo}[sys.argv[1]](*sys.argv[2:])
