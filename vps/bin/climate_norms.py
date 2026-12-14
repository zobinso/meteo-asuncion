#!/usr/bin/env python3
"""Климатические нормы 1991-2020 для ключевых точек Парагвая: средние Tmax/Tmin по дням года.
Источник: реанализ ERA5 через Open-Meteo Historical API. Результат: /var/www/meteo/norms.json (сглаживание +-7 дней).
Запускается один раз (нормы не меняются), повтор безопасен."""
import json, sys, time, pathlib, datetime as dt
import urllib.request, urllib.parse

OUT = pathlib.Path("/var/www/meteo/norms.json")
PTS = [("Asunción", -25.2637, -57.5759), ("Ciudad del Este", -25.5097, -54.6111), ("Encarnación", -27.3306, -55.8667),
       ("Pedro Juan Caballero", -22.5472, -55.7333), ("Concepción", -23.4064, -57.4344), ("Filadelfia", -22.35, -60.0333),
       ("Villarrica", -25.75, -56.4333), ("Pilar", -26.8667, -58.3), ("Salto del Guairá", -24.0667, -54.3),
       ("Coronel Oviedo", -25.45, -56.44), ("San Pedro", -24.1, -57.08), ("Fuerte Olimpo", -21.04, -57.88),
       ("Mariscal Estigarribia", -22.03, -60.62), ("Bahía Negra", -20.23, -58.17), ("Pozo Colorado", -23.49, -58.8), ("Caacupé", -25.39, -57.14)]
Y0, Y1 = 1991, 2020


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            print("retry", k, type(e).__name__, str(e)[:80], flush=True)
            time.sleep(20 * (k + 1))
    return None


def slot(d):
    return (d.month, d.day)


def main():
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text()).get("points", {})
        except Exception:
            old = {}
    res = dict(old)
    for name, la, lo in PTS:
        if name in res:
            continue
        q = {"latitude": la, "longitude": lo, "start_date": "%d-01-01" % Y0, "end_date": "%d-12-31" % Y1,
             "daily": "temperature_2m_max,temperature_2m_min", "timezone": "America/Asuncion"}
        j = get("https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(q))
        if not j:
            print("fallo", name); continue
        sums = {}
        for t, hi, lo_ in zip(j["daily"]["time"], j["daily"]["temperature_2m_max"], j["daily"]["temperature_2m_min"]):
            if hi is None or lo_ is None:
                continue
            d = dt.date.fromisoformat(t)
            if d.month == 2 and d.day == 29:
                continue
            s = sums.setdefault(slot(d), [0, 0, 0]); s[0] += hi; s[1] += lo_; s[2] += 1
        days = [dt.date(2021, 1, 1) + dt.timedelta(days=i) for i in range(365)]
        mx = [sums[slot(d)][0] / sums[slot(d)][2] for d in days]
        mn = [sums[slot(d)][1] / sums[slot(d)][2] for d in days]
        def sm(a):
            return [round(sum(a[(i + k) % 365] for k in range(-7, 8)) / 15, 1) for i in range(365)]
        res[name] = {"lat": la, "lon": lo, "tmax": sm(mx), "tmin": sm(mn)}
        print("ok", name, flush=True)
        time.sleep(12)
    out = {"source": "ERA5 reanalysis via Open-Meteo, %d-%d, 15-day smoothing" % (Y0, Y1), "updated": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "points": res}
    tmp = OUT.with_suffix(".tmp"); tmp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"))); tmp.replace(OUT)
    print("listo", len(res), "de", len(PTS))
    if len(res) < len(PTS):
        sys.exit(2)


if __name__ == "__main__":
    main()
