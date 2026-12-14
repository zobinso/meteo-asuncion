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
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", "", page, flags=re.I)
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
    nd = norm(dep)
    deps = []
    for d in DEPS:
        if re.search(r"\b" + d + r"\b", nd):
            deps.append(d)
            nd = re.sub(r"\b" + d + r"\b", " ", nd)
    return {"fenomeno": fen.strip(), "fecha": fecha.strip(), "hora": h.group(0) if h else hora.strip(),
            "resumen": resumen, "zona": zona.strip(), "deps_text": dep.strip().rstrip("."),
            "deps": deps, "emision_utc": emi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if emi else None,
            "_emi": emi}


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
