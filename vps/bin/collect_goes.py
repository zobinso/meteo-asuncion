#!/usr/bin/env python3
"""GOES-19: молнии (GLM) и инфракрасные кадры (ABI, канал 13) -> вырезка рамки + признаки по зонам.
  collect_goes.py glm      каждые 10 минут: новые файлы молний, признаки за прошедшие 10 минут
  collect_goes.py abi      каждые 10 минут: свежий ИК-кадр, вырезка и признаки
Нужны: numpy, h5netcdf, h5py (pip install numpy h5netcdf h5py).
Сырые файлы (кадр 24 МБ, молнии 0.5 МБ) удаляются сразу после обработки."""
import csv, datetime as dt, json, math, os, pathlib, re, sys, tempfile, time, urllib.parse, urllib.request
import numpy as np, h5netcdf

DATA = pathlib.Path(os.environ.get("METEO_DATA", "/var/meteo/data")) / "goes"
BUCKET = "https://noaa-goes19.s3.amazonaws.com/"
BOX = (-34.0, -16.0, -69.0, -51.0)          # юг, север, запад, восток: Парагвай + север Аргентины + юг Боливии и Бразилии
RINGS_GLM = (50, 100, 250)                  # км
RINGS_ABI = (100, 250)
COLD60, COLD40 = 213.15, 233.15             # K: вершины холоднее -60 / -40 С
CITIES = {"asuncion": (-25.29, -57.63), "ciudad_del_este": (-25.51, -54.61), "encarnacion": (-27.33, -55.87),
          "pedro_juan_caballero": (-22.55, -55.73), "concepcion": (-23.41, -57.43), "filadelfia": (-22.35, -60.03),
          "pilar": (-26.86, -58.30), "villarrica": (-25.75, -56.43)}

def zones():
    p = pathlib.Path(__file__).resolve().parents[1] / "zones.json"
    if p.exists():
        return {z["name"]: (z["lat"], z["lon"]) for z in json.loads(p.read_text())}
    z = dict(CITIES)
    for la in np.arange(-27.0, -19.4, 1.0):       # сетка 1 градус по всему Парагваю
        for lo in np.arange(-62.0, -54.0, 1.0):
            z[f"g{la:.0f}_{lo:.0f}"] = (float(la), float(lo))
    return z

def get(url, tries=3, timeout=120):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "meteo-asuncion-research"}), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                print("fail", url[:90], e); return None
            time.sleep(4 * (i + 1))

def s3_keys(prefix):
    body = get(BUCKET + "?" + urllib.parse.urlencode({"list-type": "2", "prefix": prefix, "max-keys": 1000}))
    return re.findall(r"<Key>([^<]+)</Key>", body.decode()) if body else []

def hav(lat, lon, la0, lo0):
    p = math.pi / 180
    a = np.sin((lat - la0) * p / 2) ** 2 + np.cos(la0 * p) * np.cos(lat * p) * np.sin((lon - lo0) * p / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(a))

def state():
    p = DATA / "state.json"
    try: return json.loads(p.read_text())
    except Exception: return {"glm": [], "abi": [], "glm_feat": ""}

def save_state(s):
    DATA.mkdir(parents=True, exist_ok=True)
    s["glm"], s["abi"] = s["glm"][-400:], s["abi"][-60:]
    (DATA / "state.json").write_text(json.dumps(s))

def append_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(header)
        w.writerows(rows)

# ---------- молнии ----------
EPOCH2000 = dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)

def glm_file(path):
    """Возвращает список вспышек (время UTC, широта, долгота, энергия) внутри рамки."""
    f = h5netcdf.File(path, "r")
    t0 = EPOCH2000 + dt.timedelta(seconds=float(f.variables["product_time"][()]))
    lat = np.asarray(f.variables["flash_lat"][:], dtype=float); lon = np.asarray(f.variables["flash_lon"][:], dtype=float)
    off_v = f.variables["flash_time_offset_of_first_event"]
    off = np.asarray(off_v[:]).view(np.uint16).astype(float) * float(off_v.attrs["scale_factor"]) + float(off_v.attrs["add_offset"])
    en_v = f.variables["flash_energy"]
    en = np.asarray(en_v[:]).view(np.uint16).astype(float) * float(en_v.attrs.get("scale_factor", 1)) + float(en_v.attrs.get("add_offset", 0))
    f.close()
    m = (lat >= BOX[0]) & (lat <= BOX[1]) & (lon >= BOX[2]) & (lon <= BOX[3])
    return [((t0 + dt.timedelta(seconds=float(o))).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3], f"{a:.3f}", f"{b:.3f}", f"{e:.3g}")
            for o, a, b, e in zip(off[m], lat[m], lon[m], en[m])]

def read_flashes(t_from, t_to):
    out = []
    for d in {t_from.date(), t_to.date()}:
        p = DATA / "flashes" / f"{d}.csv"
        if p.exists():
            with p.open() as f:
                for r in csv.DictReader(f):
                    t = dt.datetime.fromisoformat(r["t_utc"]).replace(tzinfo=dt.timezone.utc)
                    if t_from <= t < t_to: out.append((float(r["lat"]), float(r["lon"])))
    return np.array(out).reshape(-1, 2)

def glm_run():
    now = dt.datetime.now(dt.timezone.utc); s = state()
    hours = {(now - dt.timedelta(minutes=m)).strftime("%Y/%j/%H") for m in (0, 30, 60)}
    keys = sorted(k for h in hours for k in s3_keys(f"GLM-L2-LCFA/{h}/") if k not in s["glm"])
    for k in keys:
        m = re.search(r"_s(\d{4})(\d{3})(\d{2})(\d{2})", k)
        t = dt.datetime.strptime("".join(m.groups()), "%Y%j%H%M").replace(tzinfo=dt.timezone.utc)
        if now - t > dt.timedelta(minutes=int(os.environ.get("GLM_BACKLOG_MIN", "40"))): continue
        body = get(BUCKET + k)
        if not body: continue
        with tempfile.NamedTemporaryFile(suffix=".nc") as tf:
            tf.write(body); tf.flush()
            rows = glm_file(tf.name)
        if rows:
            day = rows[0][0][:10]
            append_csv(DATA / "flashes" / f"{day}.csv", ["t_utc", "lat", "lon", "energy"], rows)
        s["glm"].append(k); save_state(s)
    # признаки за последнюю полностью закрытую 10-минутку (с запасом на задержку файлов)
    edge = (now - dt.timedelta(minutes=2)).replace(second=0, microsecond=0)
    t1 = edge - dt.timedelta(minutes=edge.minute % 10); t0 = t1 - dt.timedelta(minutes=10)
    if s.get("glm_feat") != t1.isoformat():
        fl = read_flashes(t0, t1); rows = []
        for name, (la, lo) in zones().items():
            d = hav(fl[:, 0], fl[:, 1], la, lo) if len(fl) else np.array([])
            rows.append([t1.strftime("%Y-%m-%dT%H:%MZ"), name] + [int((d <= r).sum()) for r in RINGS_GLM])
        append_csv(DATA / "features" / f"glm_{t1:%Y-%m}.csv", ["t_end_utc", "zone"] + [f"f{r}" for r in RINGS_GLM], rows)
        s["glm_feat"] = t1.isoformat()
    save_state(s)
    return bool(s["glm"])

# ---------- инфракрасные кадры ----------
def geo_to_latlon(x, y, h=35786023.0, req=6378137.0, rpol=6356752.31414, lon0=-75.0):
    H = h + req
    with np.errstate(invalid="ignore"):
        a = np.sin(x) ** 2 + np.cos(x) ** 2 * (np.cos(y) ** 2 + (req ** 2 / rpol ** 2) * np.sin(y) ** 2)
        b = -2 * H * np.cos(x) * np.cos(y)
        c = H ** 2 - req ** 2
        rs = (-b - np.sqrt(b ** 2 - 4 * a * c)) / (2 * a)
        sx, sy, sz = rs * np.cos(x) * np.cos(y), -rs * np.sin(x), rs * np.cos(x) * np.sin(y)
        lat = np.degrees(np.arctan((req ** 2 / rpol ** 2) * sz / np.sqrt((H - sx) ** 2 + sy ** 2)))
        lon = lon0 - np.degrees(np.arctan(sy / (H - sx)))
    return lat, lon

def abi_crop(path):
    """Вырезает рамку из кадра. Возвращает (время, температура К в рамке, широты, долготы)."""
    f = h5netcdf.File(path, "r")
    p = f.variables["goes_imager_projection"].attrs
    xv, yv = f.variables["x"], f.variables["y"]
    x = np.asarray(xv[:], dtype=float) * float(xv.attrs["scale_factor"]) + float(xv.attrs["add_offset"])
    y = np.asarray(yv[:], dtype=float) * float(yv.attrs["scale_factor"]) + float(yv.attrs["add_offset"])
    g = DATA / "grid.npz"
    if g.exists():
        z = np.load(g); i0, i1, j0, j1 = [int(v) for v in z["idx"]]; lat, lon = z["lat"], z["lon"]
    else:
        st = 8
        la, lo = geo_to_latlon(x[::st][None, :], y[::st][:, None], float(p["perspective_point_height"]), float(p["semi_major_axis"]),
                               float(p["semi_minor_axis"]), float(p["longitude_of_projection_origin"]))
        m = (la >= BOX[0]) & (la <= BOX[1]) & (lo >= BOX[2]) & (lo <= BOX[3])
        jj, ii = np.where(m)
        j0, j1, i0, i1 = max(jj.min() * st - st, 0), jj.max() * st + st, max(ii.min() * st - st, 0), ii.max() * st + st
        lat, lon = geo_to_latlon(x[None, i0:i1], y[j0:j1, None], float(p["perspective_point_height"]), float(p["semi_major_axis"]),
                                 float(p["semi_minor_axis"]), float(p["longitude_of_projection_origin"]))
        lat, lon = np.broadcast_arrays(lat, lon); lat, lon = lat.astype("float32"), lon.astype("float32")
        DATA.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(g, idx=np.array([i0, i1, j0, j1]), lat=lat, lon=lon)
    cv = f.variables["CMI"]
    raw = np.asarray(cv[j0:j1, i0:i1]).view(np.uint16)
    bt = np.where(raw == 65535, np.nan, raw.astype(np.float32) * float(cv.attrs["scale_factor"]) + float(cv.attrs["add_offset"]))
    t = EPOCH2000 + dt.timedelta(seconds=float(f.variables["t"][()]))
    f.close()
    return t, bt, lat, lon

def abi_features(t, bt, lat, lon):
    rows = []
    for name, (la, lo) in zones().items():
        d = hav(lat, lon, la, lo); r = []
        for R in RINGS_ABI:
            v = bt[(d <= R) & np.isfinite(bt)]
            r += [round(float(v.min()), 1) if v.size else "", int((v < COLD60).sum()), int((v < COLD40).sum())]
        rows.append([t.strftime("%Y-%m-%dT%H:%MZ"), name] + r)
    hdr = ["t_utc", "zone"] + [f"{k}{R}" for R in RINGS_ABI for k in ("tmin", "n60_", "n40_")]
    return hdr, rows

def abi_run():
    now = dt.datetime.now(dt.timezone.utc); s = state(); done = False
    hours = {(now - dt.timedelta(minutes=m)).strftime("%Y/%j/%H") for m in (0, 60)}
    keys = sorted(k for h in hours for k in s3_keys(f"ABI-L2-CMIPF/{h}/") if re.search(r"M\dC13_G19", k) and k not in s["abi"])
    for k in keys[-3:]:
        body = get(BUCKET + k, timeout=180)
        if not body: continue
        with tempfile.NamedTemporaryFile(suffix=".nc") as tf:
            tf.write(body); tf.flush()
            t, bt, lat, lon = abi_crop(tf.name)
        q = np.clip(np.round((np.nan_to_num(bt, nan=400) - 180) * 2), 0, 255).astype(np.uint8)   # 0.5 К, 180..307.5 К
        p = DATA / "abi_c13" / f"{t:%Y-%m-%d}" / f"{t:%H%M}.npz"; p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(p, bt=q)
        hdr, rows = abi_features(t, bt, lat, lon)
        append_csv(DATA / "features" / f"abi_{t:%Y-%m}.csv", hdr, rows)
        s["abi"].append(k); done = True
    save_state(s)
    return done

def touch_status(key, ok):
    p = pathlib.Path(os.environ.get("METEO_WWW", "/var/www/meteo")) / "status.json"
    try: st = json.loads(p.read_text())
    except Exception: st = {}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    prev = st.setdefault("sources", {}).get(key, {}).get("last_ok_utc")
    st["sources"][key] = {"last_ok_utc": now if ok else prev, "ok": ok}
    st["updated_utc"] = now
    try: p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(st, ensure_ascii=False, indent=1))
    except Exception as e: print("status not written:", e)

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "glm": touch_status("goes_glm", glm_run())
    elif cmd == "abi": touch_status("goes_abi", abi_run())
    elif cmd == "glm-file": [print(*r) for r in glm_file(sys.argv[2])[:5]]
    elif cmd == "abi-file":
        t, bt, lat, lon = abi_crop(sys.argv[2]); print(t, bt.shape, float(np.nanmin(bt)), float(np.nanmax(bt)))
        hdr, rows = abi_features(t, bt, lat, lon); print(hdr); print(*rows[:3], sep="\n")
