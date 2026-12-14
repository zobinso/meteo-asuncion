#!/usr/bin/env python3
"""Official DMH warnings (Avisos meteorologicos) -> /var/www/meteo/avisos.json
Source: https://www.meteorologia.gov.py/avisos/ (latest warning, text). Runs every 10 min.
Only the official DMH text drives the public warning areas on the map."""
import json, os, re, sys, html, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://www.meteorologia.gov.py/avisos/"
WWW = os.environ.get("METEO_WWW", "/var/www/meteo")
OUT = WWW + "/avisos.json"
HIST = os.environ.get("METEO_DATA", "/var/meteo/data") + "/avisos/hist.jsonl"
ACTIVE_H = 10          # DMH shows the latest bulletin for a long time: treat as active for 10 h after issue
PY_TZ = timezone(timedelta(hours=-3))
DEPS = ["presidente hayes", "alto paraguay", "alto parana", "san pedro", "asuncion", "concepcion",
        "cordillera", "guaira", "caaguazu", "caazapa", "itapua", "misiones", "paraguari", "central",
        "neembucu", "amambay", "canindeyu", "boqueron"]


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; ClimaParaguay/1.0; +https://climaparaguay.org)"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")


def to_lines(page):
    t = re.sub(r"<!--[\s\S]*?-->", "", page)
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", "", t, flags=re.I)
    t = re.sub(r"<br\s*/?>|</(p|div|li|h\d|tr|section)>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    return [l.strip() for l in t.split("\n") if l.strip()]


def after(lines, key):
    """text after 'key:' (same line or next non-empty line)"""
    for i, l in enumerate(lines):
        m = re.match(key + r"\s*:?\s*(.*)", l, flags=re.I)
        if m:
            rest = m.group(1).strip()
            if rest:
                return i, rest
            if i + 1 < len(lines):
                return i + 1, lines[i + 1]
    return None, ""


def parse(page):
    L = to_lines(page)
    i0, fen = after(L, r"Fen[oó]meno esperado")
    if not fen:
        return None
    _, fecha = after(L, r"Fecha")
    ih, hora = after(L, r"Hora de emisi[oó]n")
    iz, zona = after(L, r"Zona de cobertura")
    idp, dep = after(L, r"Departamentos afectados")
    # departments may continue on following lines until a counter / footer
    if idp is not None:
        j = idp + 1
        while j < len(L) and not re.match(r"^(\d+\s*[kKmM]?$|Veces|INICIO|AVISO)", L[j]) and len(dep) < 600:
            dep += " " + L[j]
            j += 1
    # summary paragraph = lines between the hour line and 'Zona de cobertura'
    resumen = ""
    if ih is not None and iz is not None and iz > ih + 1:
        resumen = " ".join(L[ih + 1:iz]).strip()
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", fecha)
    h = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", hora)
    emi = None
    if m and h:
        emi = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), int(h.group(1)), int(h.group(2)),
                       int(h.group(3) or 0), tzinfo=PY_TZ)
    dep = re.split(r"\s*(?:-->|Fecha:|Hora de)", dep)[0].strip()
    dep = re.split(r"\.(?:\s|$)", dep)[0].strip()
    nd = norm(dep)
    deps = []
    for d in DEPS:
        if re.search(r"\b" + d + r"\b", nd):
            deps.append(d)
            nd = re.sub(r"\b" + d + r"\b", " ", nd)
    return {"fenomeno": fen.strip(), "fecha": fecha.strip(), "hora": h.group(0) if h else hora.strip(),
            "resumen": resumen, "zona": zona.strip(), "deps_text": dep.strip().rstrip("."),
            "deps": deps, "parts": parts_of(dep), "emision_utc": emi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if emi else None,
            "_emi": emi}


QUAL = {"norte": "n", "sur": "s", "este": "e", "oeste": "w", "centro": "c",
        "noreste": "ne", "noroeste": "nw", "sureste": "se", "suroeste": "sw"}


def parts_of(dep_text):
    """'oeste y centro de Caazapa, Misiones' -> {'caazapa': ['w','c'], 'misiones': []}"""
    res = {}
    for seg in re.split(r",|;", dep_text):
        n = norm(seg).strip()
        name = None
        for d in DEPS:
            m = re.search(r"\b" + d + r"\b", n)
            if m:
                name = d
                pre = n[:m.start()]
                break
        if not name:
            continue
        q = []
        for w in re.findall(r"[a-z]+", pre):
            if w in QUAL:
                q.append(QUAL[w])
        res.setdefault(name, [])
        res[name] += [x for x in q if x not in res[name]]
    return res


def clip_rect(ring, x0, x1, y0, y1):
    """Sutherland-Hodgman clip of a ring (lon,lat) to a rectangle"""
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            a, b = pts[i - 1], pts[i]
            ia, ib = inside(a), inside(b)
            if ib:
                if not ia:
                    out.append(inter(a, b))
                out.append(b)
            elif ia:
                out.append(inter(a, b))
        return out
    pts = [tuple(p) for p in ring[:-1]]
    for ins, inter in (
        (lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
        (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
        (lambda p: p[1] >= y0, lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0)),
        (lambda p: p[1] <= y1, lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1)),
    ):
        if not pts:
            break
        pts = clip(pts, ins, inter)
    if len(pts) < 3:
        return None
    pts.append(pts[0])
    return [[round(x, 3), round(y, 3)] for x, y in pts]


def areas_for(avisos_idx, parts):
    try:
        deps = json.load(open("/opt/meteo/repo/site/deps.geojson"))["features"]
    except Exception as e:
        print("deps:", e)
        return []
    feats = []
    for f in deps:
        n = f["properties"]["n"]
        if n not in parts:
            continue
        ring = f["geometry"]["coordinates"][0]
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        w, e, s, nn = min(xs), max(xs), min(ys), max(ys)
        q = set(parts[n])
        ew = set()
        ns = set()
        for k in q:
            if "w" in k and k != "c": ew.add(0)
            if "e" in k and k != "c" and k != "sw" and k != "nw" or k in ("ne", "se"): ew.add(2)
            if k in ("nw", "sw", "w"): ew.add(0)
            if k in ("n", "ne", "nw"): ns.add(0)
            if k in ("s", "se", "sw"): ns.add(2)
        if "c" in q:
            if ew or not ns:
                ew.add(1)
            if ns or not ew:
                ns.add(1)
        x0, x1, y0, y1 = w, e, s, nn
        if ew:
            a, b = min(ew), max(ew)
            x0, x1 = w + (e - w) * a / 3, w + (e - w) * (b + 1) / 3
        if ns:
            a, b = min(ns), max(ns)
            y1, y0 = nn - (nn - s) * a / 3, nn - (nn - s) * (b + 1) / 3
        ring2 = clip_rect(ring, x0, x1, y0, y1) if (ew or ns) else ring
        if ring2:
            feats.append({"type": "Feature", "properties": {"dep": n, "i": avisos_idx},
                          "geometry": {"type": "Polygon", "coordinates": [ring2]}})
    return feats


def main():
    now = datetime.now(timezone.utc)
    try:
        page = fetch()
    except Exception as e:
        print("fetch failed:", e)
        return 1
    a = parse(page)
    avisos = []
    if a:
        emi = a.pop("_emi")
        age = (now - emi.astimezone(timezone.utc)).total_seconds() / 3600 if emi else 999
        a["age_h"] = round(age, 1)
        a["active"] = bool(a["deps"]) and -1 <= age <= ACTIVE_H
        a["source"] = URL
        a["areas"] = areas_for(0, a["parts"])
        avisos.append(a)
        try:
            os.makedirs(os.path.dirname(HIST), exist_ok=True)
            key = (a["fecha"], a["hora"], a["fenomeno"][:40])
            seen = set()
            if os.path.exists(HIST):
                for ln in open(HIST):
                    try:
                        o = json.loads(ln)
                        seen.add((o["fecha"], o["hora"], o["fenomeno"][:40]))
                    except Exception:
                        pass
            if key not in seen:
                with open(HIST, "a") as f:
                    f.write(json.dumps(a, ensure_ascii=False) + "\n")
        except Exception as e:
            print("hist:", e)
    out = {"updated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "avisos": avisos}
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(out, f, ensure_ascii=False)
    os.replace(tmp, OUT)
    os.chmod(OUT, 0o644)
    print("ok", json.dumps(avisos, ensure_ascii=False)[:600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
