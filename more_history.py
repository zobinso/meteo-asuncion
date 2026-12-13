#!/usr/bin/env python3
"""Старые годы и остальные станции Парагвая и соседей."""
import time, sys, urllib.parse, concurrent.futures as cf
import collect as c
OLD = c.STATIONS
NEW = ["SGME", "SGEN", "SGCO", "SGPJ", "SGPI", "SGFI"]  # Чако, Энкарнасьон, Консепсьон, Педро-Хуан, Пилар, Филадельфия
t0 = time.time()
jobs = [(s, y) for s in OLD for y in range(1995, 2018)] + [(s, y) for s in NEW for y in range(1995, 2027)]
jobs.sort(key=lambda j: (j[0] != "SGAS", j[1] != 1998))
def one(job):
    st, y = job
    rel = f"metar_history/{st}_{y}.csv"
    if (c.ROOT / rel).exists(): return
    if time.time() - t0 > 140: return
    q = [("station", st), ("data", "all"), ("year1", y), ("month1", 1), ("day1", 1), ("year2", y+1), ("month2", 1), ("day2", 1), ("tz", "Etc/UTC"), ("format", "onlycomma")]
    c.save(rel, c.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + urllib.parse.urlencode(q), tries=2))
    time.sleep(0.5)
with cf.ThreadPoolExecutor(4) as ex: list(ex.map(one, jobs))
print("осталось", sum(not (c.ROOT / f"metar_history/{s}_{y}.csv").exists() for s, y in jobs))
