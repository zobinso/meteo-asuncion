#!/usr/bin/env python3
"""Журнал прогнозов: только дописывается; каждая запись содержит хеш предыдущей (цепочка SHA-256).
Так задним числом нельзя подправить ни один прогноз, не сломав всю цепочку.
  forecast_log.py issue   - записать текущий «тихий» прогноз (климатологическая база для SGAS)
  forecast_log.py anchor  - проверить цепочку, опубликовать головной хеш (сайт + Telegram = внешняя метка времени)
  forecast_log.py verify  - проверить целостность"""
import datetime as dt, hashlib, json, os, pathlib, shutil, sys, urllib.parse, urllib.request
DATA = pathlib.Path("/var/meteo/data"); WWW = pathlib.Path("/var/www/meteo")
LOG = DATA / "forecast_log" / "log.jsonl"; MODEL = DATA / "models" / "clim_sgas.json"
ZERO = "0" * 64

def records():
    return [json.loads(l) for l in LOG.read_text().splitlines() if l.strip()] if LOG.exists() else []

def digest(prev, body):
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)).encode()).hexdigest()

def verify():
    prev, n = ZERO, 0
    for r in records():
        body = {k: v for k, v in r.items() if k not in ("prev", "hash")}
        if r.get("prev") != prev or r.get("hash") != digest(prev, body): return False, n, prev
        prev, n = r["hash"], n + 1
    return True, n, prev

def issue():
    if not MODEL.exists(): print("модели ещё нет, пропуск"); return
    m = json.loads(MODEL.read_text())
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    ok, n, prev = verify()
    if not ok: print("ЦЕПОЧКА НАРУШЕНА, не пишу"); sys.exit(2)
    if any(r.get("issued_utc") == now.isoformat() for r in records()[-5:]): print("запись за этот час уже есть"); return
    body = {"seq": n + 1, "issued_utc": now.isoformat(), "model": m["model"], "station": m["station"],
            "valid_from": now.isoformat(), "valid_to": (now + dt.timedelta(hours=3)).isoformat(),
            "event": "ветер/порыв >=32 kt или гроза при >=25 kt", "p": m["p3h"][f"{now.month}-{now.hour}"]}
    rec = dict(body, prev=prev, hash=digest(prev, body))
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush(); os.fsync(f.fileno())
    print("записано", rec["seq"], rec["p"])

def anchor():
    ok, n, head = verify()
    WWW.mkdir(parents=True, exist_ok=True)
    (WWW / "log_head.json").write_text(json.dumps({"updated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "records": n, "head_sha256": head, "chain_ok": ok}))
    if LOG.exists(): shutil.copyfile(LOG, WWW / "forecast_log.jsonl")
    tok = os.environ.get("TG_TOKEN")
    if tok:
        text = f"Журнал прогнозов: записей {n}, цепочка {'ЦЕЛА' if ok else 'НАРУШЕНА'}, хеш {head[:16]}"
        try:
            urllib.request.urlopen("https://api.telegram.org/bot" + tok + "/sendMessage?" + urllib.parse.urlencode(
                {"chat_id": os.environ.get("TG_CHAT", ""), "text": text}), timeout=30).read()
        except Exception as e:
            print("telegram не ушёл:", type(e).__name__)
    print("якорь", n, ok, head[:16])

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "issue": issue()
    elif cmd == "anchor": anchor()
    elif cmd == "verify": print(verify())
    else: print(__doc__)
