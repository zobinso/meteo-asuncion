#!/usr/bin/env python3
"""То же, что collect.py storm, но в 16 потоков и с остановкой по времени."""
import time, concurrent.futures as cf
import collect as c
t0 = time.time()
todo = []
for day, hour in [(342, h) for h in range(20, 24)] + [(343, 0), (343, 1)]:
    todo += c.s3_keys(f"GLM-L2-LCFA/2026/{day}/{hour:02d}/")
    todo += [k for k in c.s3_keys(f"ABI-L2-CMIPF/2026/{day}/{hour:02d}/") if "C13_" in k]
todo = [k for k in todo if not (c.ROOT / "goes" / k).exists()]
print("осталось скачать", len(todo))
def one(k):
    if time.time() - t0 < 140:
        c.save("goes/" + k, c.get(c.BUCKET + k, tries=2))
with cf.ThreadPoolExecutor(16) as ex:
    list(ex.map(one, todo))
