#!/usr/bin/env python3
"""Приём и выдача отметок погоды от людей («идёт ли у вас дождь»).
Слушает 127.0.0.1:8787, наружу его выставляет Caddy (/api/*).
Хранит: /var/meteo/data/reports/reports.jsonl (только время, округлённая точка, вид явления, хэш IP с солью).
"""
import json, os, time, hashlib, threading, pathlib, datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

D = pathlib.Path("/var/meteo/data/reports")
D.mkdir(parents=True, exist_ok=True)
F = D / "reports.jsonl"
SALTF = D / ".salt"
if not SALTF.exists():
    SALTF.write_text(os.urandom(16).hex())
SALT = SALTF.read_text().strip()

KINDS = {"rain_light", "rain_heavy", "hail", "storm", "wind", "flood", "dry"}
VISIBLE = 3 * 3600          # на карте показываем 3 часа
MIN_GAP = 60                # секунд между отметками с одного адреса
PER_DAY = 40
GLOBAL_PER_HOUR = 800
LAT = (-35.0, -14.0)
LON = (-66.0, -50.0)

lock = threading.Lock()
recent = []                 # [{t, lat, lon, k}]
hits = {}                   # ip-хэш -> [время, ...]
gl = []                     # времена всех отметок за час


def load():
    if not F.exists():
        return
    lim = time.time() - VISIBLE
    for line in F.read_text().splitlines()[-5000:]:
        try:
            r = json.loads(line)
            if r["ts"] >= lim:
                recent.append({"t": r["ts"], "lat": r["lat"], "lon": r["lon"], "k": r["k"]})
        except Exception:
            pass


def client_ip(h):
    x = h.headers.get("X-Forwarded-For")
    return (x.split(",")[0].strip() if x else h.client_address[0])


class H(BaseHTTPRequestHandler):
    server_version = "cp-reports"

    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.split("?")[0] != "/api/reports":
            return self.send(404, {"error": "not found"})
        lim = time.time() - VISIBLE
        with lock:
            recent[:] = [r for r in recent if r["t"] >= lim]
            out = list(recent)
        self.send(200, {"now": int(time.time()), "reports": out})

    def do_POST(self):
        if self.path.split("?")[0] != "/api/report":
            return self.send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 512:
                return self.send(400, {"error": "bad size"})
            d = json.loads(self.rfile.read(n))
            lat = float(d["lat"]); lon = float(d["lon"]); k = str(d["k"])
        except Exception:
            return self.send(400, {"error": "bad request"})
        if k not in KINDS or not (LAT[0] <= lat <= LAT[1] and LON[0] <= lon <= LON[1]):
            return self.send(400, {"error": "bad value"})
        now = time.time()
        ip = hashlib.sha256((SALT + client_ip(self)).encode()).hexdigest()[:12]
        with lock:
            hs = [x for x in hits.get(ip, []) if x > now - 86400]
            g = [x for x in gl if x > now - 3600]
            if hs and now - hs[-1] < MIN_GAP:
                hits[ip] = hs
                return self.send(429, {"error": "wait"})
            if len(hs) >= PER_DAY or len(g) >= GLOBAL_PER_HOUR:
                hits[ip] = hs
                return self.send(429, {"error": "limit"})
            hs.append(now); hits[ip] = hs; g.append(now); gl[:] = g
            rec = {"ts": int(now), "iso": dt.datetime.utcfromtimestamp(now).isoformat(timespec="seconds") + "Z",
                   "lat": round(lat, 3), "lon": round(lon, 3), "k": k, "ip": ip}
            with F.open("a") as f:
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            recent.append({"t": rec["ts"], "lat": rec["lat"], "lon": rec["lon"], "k": k})
        self.send(200, {"ok": True})


if __name__ == "__main__":
    load()
    ThreadingHTTPServer(("127.0.0.1", 8787), H).serve_forever()
