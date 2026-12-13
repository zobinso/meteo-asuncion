#!/usr/bin/env python3
"""Ночь 8 декабря 2026: молнии (GLM) и температура верхушек облаков (канал 13) вокруг Асунсьона."""
import glob, re, math, datetime as dt, json
import numpy as np, h5py

LAT0, LON0 = -25.24, -57.52   # аэропорт
TZ = dt.timedelta(hours=-3)

def t_start(path):
    s = re.search(r"_s(\d{13})", path).group(1)
    return dt.datetime.strptime(s, "%Y%j%H%M%S")

def dist_bearing(lat, lon):
    dy = (lat - LAT0) * 111.2
    dx = (lon - LON0) * 111.2 * math.cos(math.radians(LAT0))
    return np.hypot(dx, dy), (np.degrees(np.arctan2(dx, dy)) + 360) % 360

# молнии
flashes = []
for f in glob.glob("data/goes/GLM-L2-LCFA/**/*.nc", recursive=True):
    with h5py.File(f) as h:
        flashes += [(t_start(f), a, b) for a, b in zip(h["flash_lat"][:], h["flash_lon"][:])]
ft = [x[0] for x in flashes]
d, br = dist_bearing(np.array([x[1] for x in flashes]), np.array([x[2] for x in flashes]))
print("вспышек всего", len(flashes))

# геометрия снимка: перевод x/y спутника в широту/долготу
def latlon(h):
    def dec(n):
        v = h[n]; return v[:] * v.attrs["scale_factor"][0] + v.attrs["add_offset"][0]
    x, y = dec("x"), dec("y")
    p = h["goes_imager_projection"].attrs
    req, rpol = p["semi_major_axis"][0], p["semi_minor_axis"][0]
    H = p["perspective_point_height"][0] + req
    lam0 = math.radians(p["longitude_of_projection_origin"][0])
    # окно +-4.5 градуса вокруг Асунсьона: сначала грубо находим его индексы
    xs, ys = x[::20], y[::20]
    def conv(x, y):
        X, Y = np.meshgrid(x, y)
        a = np.sin(X)**2 + np.cos(X)**2 * (np.cos(Y)**2 + (req/rpol)**2 * np.sin(Y)**2)
        b = -2 * H * np.cos(X) * np.cos(Y); c = H*H - req*req
        with np.errstate(invalid="ignore"):
            rs = (-b - np.sqrt(b*b - 4*a*c)) / (2*a)
        sx = rs*np.cos(X)*np.cos(Y); sy = -rs*np.sin(X); sz = rs*np.cos(X)*np.sin(Y)
        lat = np.degrees(np.arctan((req/rpol)**2 * sz / np.sqrt((H-sx)**2 + sy**2)))
        lon = np.degrees(lam0 - np.arctan(sy/(H-sx)))
        return lat, lon
    la, lo = conv(xs, ys)
    m = (abs(la-LAT0) < 4.5) & (abs(lo-LON0) < 4.5)
    r, c_ = np.where(m)
    ry = slice(r.min()*20, r.max()*20+20); cx = slice(c_.min()*20, c_.max()*20+20)
    la, lo = conv(x[cx], y[ry])
    return ry, cx, la, lo

images, geo = [], None
for f in sorted(glob.glob("data/goes/ABI-L2-CMIPF/**/*.nc", recursive=True), key=t_start):
    with h5py.File(f) as h:
        if geo is None:
            geo = latlon(h)
        ry, cx, la, lo = geo
        v = h["CMI"]; raw = v[ry, cx]
        tc = raw.astype("float32") * v.attrs["scale_factor"][0] + v.attrs["add_offset"][0] - 273.15
        tc[raw == v.attrs["_FillValue"][0]] = np.nan
        images.append((t_start(f), tc))
dpx, _ = dist_bearing(geo[2], geo[3])
print("снимков", len(images))

rows = []
t = dt.datetime(2026, 12, 8, 20, 0)
end = dt.datetime(2026, 12, 9, 2, 0)
while t < end:
    sel = np.array([t <= x < t + dt.timedelta(minutes=10) for x in ft])
    row = {"local": (t + TZ).strftime("%H:%M")}
    for r in (30, 100, 250):
        row[f"f{r}"] = int((sel & (d < r)).sum())
    near = sel & (d < 250)
    for name, lo_, hi in (("N", 315, 45), ("E", 45, 135), ("S", 135, 225), ("W", 225, 315)):
        inside = ((br >= lo_) | (br < hi)) if lo_ > hi else ((br >= lo_) & (br < hi))
        row[name] = int((near & inside).sum())
    im = [a for ti, a in images if t <= ti < t + dt.timedelta(minutes=10)]
    if im:
        a = im[0]
        for r in (30, 100):
            row[f"tmin{r}"] = round(float(np.nanmin(a[dpx < r])))
        row["cold100"] = round(100*float(np.mean(a[dpx < 100] < -60)))
    rows.append(row)
    t += dt.timedelta(minutes=10)

keys = ["local","f30","f100","f250","N","E","S","W","tmin30","tmin100","cold100"]
print(" ".join(k.rjust(7) for k in keys))
for r in rows:
    print(" ".join(str(r.get(k, "-")).rjust(7) for k in keys))
json.dump(rows, open("data/storm_table.json", "w"))
np.savez_compressed("data/storm_window.npz", lat=geo[2], lon=geo[3],
                    t=np.array([(ti+TZ).strftime("%H:%M") for ti, _ in images]), tc=np.stack([a for _, a in images]))
