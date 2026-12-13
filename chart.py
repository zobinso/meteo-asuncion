import csv, json, glob, datetime as dt, collections
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as md
TZ = dt.timedelta(hours=-3)
obs = []
for f in glob.glob("data/metar_history/SGAS_*.csv"):
    for r in csv.DictReader(open(f)):
        def num(k):
            try: return float(r[k])
            except (ValueError, KeyError, TypeError): return None
        q = num("alti"); g = num("gust"); s = num("sknt")
        obs.append((dt.datetime.strptime(r["valid"], "%Y-%m-%d %H:%M"), q*33.8639 if q else None, max(g or 0, s or 0)*1.852))
obs.sort(key=lambda x: x[0])
# статистика: независимые эпизоды сильного ветра (пауза не меньше 6 часов)
for thr in (60, 70, 90):
    ev, last = collections.Counter(), None
    for t, p, w in obs:
        if w >= thr:
            if last is None or t - last > dt.timedelta(hours=6): ev[t.year] += 1
            last = t
    print(f"эпизоды >= {thr} км/ч:", sum(ev.values()), dict(sorted(ev.items())))
print("замеров", len(obs), "с", obs[0][0], "по", obs[-1][0])
rows = json.load(open("data/storm_table.json"))
def lt(s):
    h, m = map(int, s.split(":")); return dt.datetime(2026,12,8,h,m)
x = [lt(r["local"]) for r in rows]
a, b = x[0], dt.datetime(2026,12,8,22,50)
o = [(t+TZ, p, w) for t, p, w in obs if a <= t+TZ <= b]
fig, ax = plt.subplots(3, 1, figsize=(11, 9), sharex=True, facecolor="#161616")
for s in ax:
    s.set_facecolor("#262626"); s.tick_params(colors="#c6c6c6"); s.grid(color="#393939")
    for sp in s.spines.values(): sp.set_color("#525252")
    s.axvspan(dt.datetime(2026,12,8,21,30), dt.datetime(2026,12,8,22,0), color="#fa4d56", alpha=.25)
ax[0].bar(x, [r["f30"] for r in rows], width=8/1440, color="#f1c21b")
ax[0].set_title("Молнии в радиусе 30 км от аэропорта, за 10 минут", color="#f4f4f4", loc="left")
ax[1].plot([t for t,p,w in o if p], [p for t,p,w in o if p], "-o", color="#78a9ff")
ax[1].set_title("Давление в аэропорту, гПа (точка = замер)", color="#f4f4f4", loc="left")
ax[2].plot([t for t,p,w in o], [w for t,p,w in o], "-o", color="#42be65")
ax[2].set_title("Ветер или порывы в аэропорту, км/ч. Красная полоса: удар по городу", color="#f4f4f4", loc="left")
ax[2].xaxis.set_major_formatter(md.DateFormatter("%H:%M"))
fig.suptitle("Асунсьон, 8 декабря 2026 (местное время)", color="#f4f4f4", fontsize=15)
plt.tight_layout(); plt.savefig("shtorm_8_dekabrya.png", dpi=130, facecolor=fig.get_facecolor())
