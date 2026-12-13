#!/usr/bin/env python3
"""Запись кадров аргентинских радаров (SINARAME/RMA) — архив, которого нигде нет.
Сайт хранит ~5 часов, поэтому запись идёт каждые 10 мин. Только стандартная библиотека.
Кадры лежат в $METEO_DATA/radar/RMAn/ГГГГММДД/ЧЧММСС.png (имя = местное время UTC-3, как у источника),
журнал: radar/manifest.csv (радар, кадр UTC, получен UTC, байт, sha256, Last-Modified).
ВАЖНО: кадры НЕ публиковать (условия использования радарного сайта не подтверждены). Не коммитить в публичный репозиторий.
Охват (S,W,N,E) снят с карты сайта 13.12.2026 и записан в radar/bounds.json."""
import os, sys, json, time, hashlib, pathlib, datetime as dt, urllib.request, urllib.error

BASE = "https://radares.hidricosargentina.gob.ar/cache/"
DATA = pathlib.Path(os.environ.get("METEO_DATA", "/var/meteo/data")) / "radar"
WWW = pathlib.Path(os.environ.get("METEO_WWW", "/var/www/meteo"))
TZ = dt.timezone(dt.timedelta(hours=-3))
UA = {"User-Agent": "meteo-asuncion-research (non-commercial storm warning; contact via github zobinso/meteo-asuncion)"}
# RMA3 Las Lomitas, RMA4 Resistencia, RMA5 Bernardo de Irigoyen, RMA8 Mercedes, RMA13 Ituzaingó (кадров пока нет)
RADARS = {
    "RMA3": [-26.90079, -62.92504, -22.55981, -58.17776],
    "RMA4": [-29.62225, -61.48056, -25.28127, -56.62154],
    "RMA5": [-28.44859, -56.07523, -24.10761, -51.26637],
    "RMA8": [-31.36639, -60.51451, -27.02541, -55.57509],
    "RMA13": None,
}
LOOKBACK_H = 6        # сайт держит ~5 ч
PERM_MISS_MIN = 100   # кадр, которого нет дольше этого, считаем пропущенным навсегда

def fetch(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
            return r.read(), r.headers.get("Last-Modified", "")
    except urllib.error.HTTPError as e:
        return (None, str(e.code))
    except Exception as e:
        return (None, "err")

def main():
    now = dt.datetime.now(dt.timezone.utc)
    DATA.mkdir(parents=True, exist_ok=True)
    bj = DATA / "bounds.json"
    if not bj.exists(): bj.write_text(json.dumps(RADARS, indent=1))
    sp = DATA / "state.json"
    try: st = json.loads(sp.read_text())
    except Exception: st = {}
    miss = set(st.get("miss", []))
    man = DATA / "manifest.csv"
    if not man.exists(): man.write_text("radar,frame_utc,fetched_utc,bytes,sha256,last_modified\n")
    got = 0; tried = 0; errs = 0
    end = now.astimezone(TZ).replace(second=0, microsecond=0)
    end -= dt.timedelta(minutes=end.minute % 10)
    for rid in RADARS:
        for k in range(LOOKBACK_H * 6 + 1):
            t = end - dt.timedelta(minutes=10 * k)
            name = t.strftime("%Y%m%d%H%M%S")
            key = f"{rid}/{name}"
            f = DATA / rid / name[:8] / (name[8:] + ".png")
            if f.exists() or key in miss: continue
            tried += 1
            body, lm = fetch(f"{BASE}{rid}/{name}.png")
            if body and body[:4] == b"\x89PNG":
                f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(body); got += 1
                with man.open("a") as m:
                    m.write(f"{rid},{t.astimezone(dt.timezone.utc).isoformat(timespec='seconds')},{now.isoformat(timespec='seconds')},{len(body)},{hashlib.sha256(body).hexdigest()},{lm}\n")
            else:
                if lm == "err": errs += 1
                elif (now - t.astimezone(dt.timezone.utc)).total_seconds() > PERM_MISS_MIN * 60: miss.add(key)
            time.sleep(0.15)
    cutoff = (now - dt.timedelta(hours=LOOKBACK_H + 2)).astimezone(TZ).strftime("%Y%m%d%H%M%S")
    st["miss"] = sorted(x for x in miss if x.split("/")[1] >= cutoff)
    sp.write_text(json.dumps(st))
    # статус
    try:
        WWW.mkdir(parents=True, exist_ok=True); p = WWW / "status.json"
        try: s = json.loads(p.read_text())
        except Exception: s = {}
        ok = errs == 0 or got > 0
        old = s.setdefault("sources", {}).get("radar", {})
        s["sources"]["radar"] = {"last_ok_utc": now.isoformat(timespec="seconds") if ok else old.get("last_ok_utc"), "ok": ok, "note": f"новых кадров {got}, сетевых ошибок {errs}"}
        s["updated_utc"] = now.isoformat(timespec="seconds"); p.write_text(json.dumps(s, ensure_ascii=False, indent=1))
    except Exception as e:
        print("status fail", e)
    print(f"radar: запрошено {tried}, новых {got}, ошибок сети {errs}")

if __name__ == "__main__":
    main()
