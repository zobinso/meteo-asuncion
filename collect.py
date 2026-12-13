#!/usr/bin/env python3
"""Сборщик открытых погодных данных вокруг Асунсьона. Только стандартная библиотека.
  python3 collect.py history   -- архив метеостанций аэропортов с 2018 года
  python3 collect.py storm     -- молнии и ИК-снимки GOES-19 за ночь 8 декабря 2026
  python3 collect.py live      -- свежие данные каждые 10 минут (Ctrl+C чтобы остановить)
"""
import csv, datetime as dt, gzip, json, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent / "data"
STATIONS = ["SGAS", "SGES", "SARF", "SARE", "SARP", "SARI"]  # Асунсьон, Сьюдад-дель-Эсте, Формоса, Ресистенсия, Посадас, Игуасу
POINTS = {"asuncion": (-25.29, -57.63), "villeta": (-25.51, -57.56), "alberdi": (-26.19, -58.14),
          "formosa": (-26.18, -58.17), "clorinda": (-25.28, -57.72), "pilar": (-26.86, -58.30),
          "benjamin_aceval": (-24.97, -57.57), "paraguari": (-25.62, -57.15)}
BUCKET = "https://noaa-goes19.s3.amazonaws.com/"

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

def save(rel, data):
    if not data:
        return False
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(p)
    print("  сохранено", rel, len(data) // 1024, "КБ")
    return True

def history():
    this_year = dt.datetime.now(dt.timezone.utc).year
    for st in STATIONS:
        for y in range(2018, this_year + 1):
            rel = f"metar_history/{st}_{y}.csv"
            if (ROOT / rel).exists() and y < this_year:
                continue
            q = [("station", st), ("data", "all"), ("year1", y), ("month1", 1), ("day1", 1),
                 ("year2", y + 1), ("month2", 1), ("day2", 1), ("tz", "Etc/UTC"), ("format", "onlycomma")]
            save(rel, get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + urllib.parse.urlencode(q)))
            time.sleep(2)

def s3_keys(prefix):
    keys, token = [], None
    while True:
        q = {"list-type": "2", "prefix": prefix}
        if token:
            q["continuation-token"] = token
        body = get(BUCKET + "?" + urllib.parse.urlencode(q))
        if not body:
            return keys
        text = body.decode()
        keys += re.findall(r"<Key>([^<]+)</Key>", text)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", text)
        if not m:
            return keys
        token = m.group(1)

def storm():
    # 8 декабря 17:00-22:00 по Асунсьону = 20:00 UTC 8-го до 01:00 UTC 9-го
    hours = [(342, h) for h in range(20, 24)] + [(343, 0)]
    for day, hour in hours:
        for product, flt in (("GLM-L2-LCFA", ""), ("ABI-L2-CMIPF", "C13_")):
            keys = [k for k in s3_keys(f"{product}/2026/{day}/{hour:02d}/") if flt in k]
            print(product, day, hour, "файлов:", len(keys))
            for k in keys:
                rel = "goes/" + k
                if not (ROOT / rel).exists():
                    save(rel, get(BUCKET + k))

DMH_URL = "https://www.meteorologia.gov.py/emas/data.json"
DMH_CSV = "dmh_observations.csv"
DMH_COLS = ["utc", "station", "name", "city", "lat", "lon", "temp_c", "humidity", "p_station_hpa",
            "p_sea_hpa", "rain_mm", "wind_dir", "wind_ms"]

def add_dmh(raw):
    """Дописывает новые замеры станций метеослужбы в один файл data/dmh_observations.csv."""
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

def once():
    now = dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%MZ")
    day = now.strftime("%Y-%m-%d")
    print(stamp)
    raw = get(DMH_URL)
    if raw:
        save(f"live/{day}/dmh_{stamp}.json.gz", gzip.compress(raw))
        try:
            add_dmh(raw)
        except Exception as e:
            print("  не разобрал фид метеослужбы:", e)
    save(f"live/{day}/metar_{stamp}.json", get(
        "https://aviationweather.gov/api/data/metar?format=json&hours=2&ids=" + ",".join(STATIONS)))
    q = {"latitude": ",".join(str(a) for a, _ in POINTS.values()),
         "longitude": ",".join(str(b) for _, b in POINTS.values()),
         "minutely_15": "precipitation,wind_gusts_10m",
         "hourly": "pressure_msl,cape,wind_speed_10m,wind_direction_10m,wind_gusts_10m",
         "forecast_days": 2, "past_days": 1, "timezone": "UTC"}
    save(f"live/{day}/openmeteo_{stamp}.json",
         get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q)))

def live():
    while True:
        try:
            once()
        except Exception as e:
            print("ошибка:", e)
        sys.stdout.flush()
        time.sleep(600)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    jobs = {"history": history, "storm": storm, "once": once, "live": live}
    if cmd not in jobs:
        sys.exit(__doc__)
    jobs[cmd]()
