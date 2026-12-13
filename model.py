#!/usr/bin/env python3
"""Первая модель: будет ли в аэропорту Асунсьона ветер >= 60 км/ч в ближайшие 3 часа."""
import glob, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score, average_precision_score

def load(st):
    fs = sorted(glob.glob(f"data/metar_history/{st}_*.csv"))
    d = pd.concat([pd.read_csv(f, low_memory=False, na_values="M") for f in fs], ignore_index=True)
    d["t"] = pd.to_datetime(d["valid"])
    for k in ("alti","sknt","gust","drct","tmpf","dwpf"):
        d[k] = pd.to_numeric(d.get(k), errors="coerce")
    d["p"] = d.alti * 33.8639
    d.loc[(d.p < 960) | (d.p > 1045), "p"] = np.nan
    d["w"] = d[["sknt","gust"]].max(axis=1) * 1.852
    d.loc[d.w > 220, "w"] = np.nan
    d["ts"] = d.metar.fillna("").str.contains(r"(?:^| )[+-]?(?:VC)?TS").astype(float)
    g = d.set_index("t")[["p","w","drct","tmpf","dwpf","ts"]].resample("1h").agg(
        {"p":"last","w":"max","drct":"last","tmpf":"last","dwpf":"last","ts":"max"})
    return g, len(fs)

a, n = load("SGAS")
print("файлов SGAS:", n, "годы", a.index.min().year, "-", a.index.max().year)

# эпизоды
ev = []
for t, v in a.w[a.w >= 70].items():
    if not ev or t - ev[-1] > pd.Timedelta("6h"): ev.append(t)
print("эпизодов >= 70 км/ч:", len(ev))
drop = a.p.rolling("3h", min_periods=1).max() - a.p
# признак: гроза 2-6 часов назад, час назад тихо, потом давление вниз
pat = fall = storm = 0
for t in ev:
    before = a.loc[t-pd.Timedelta("6h"): t-pd.Timedelta("2h")]
    lull = a.w.loc[t-pd.Timedelta("1h")] if t-pd.Timedelta("1h") in a.index else np.nan
    f = drop.loc[t] >= 4
    s = before.ts.max() == 1
    fall += bool(f); storm += bool(s); pat += bool(f and s and lull < 30)
print(f"перед ударом: давление упало на 4+ гПа за 3 ч: {fall}; гроза 2-6 ч назад: {storm}; весь рисунок целиком: {pat}")
for y, m, d_ in ((1998,3,21),(1998,3,22)):
    print(f"--- {y}-{m:02d}-{d_} (UTC), часы с ветром >=40:")
    s = a.loc[f"{y}-{m:02d}-{d_}"]
    print(s[s.w >= 40][["p","w","ts"]].round(1).to_string() if (s.w >= 40).any() else "нет")

def feats(g, pre):
    x = pd.DataFrame(index=g.index)
    x[pre+"p"] = g.p.ffill(limit=2)
    for h in (1,3,6,24): x[f"{pre}dp{h}"] = x[pre+"p"] - x[pre+"p"].shift(h)
    x[pre+"w"] = g.w; x[pre+"wmax6"] = g.w.rolling(6, min_periods=1).max()
    x[pre+"sin"] = np.sin(np.radians(g.drct)); x[pre+"cos"] = np.cos(np.radians(g.drct))
    x[pre+"t"] = g.tmpf; x[pre+"td"] = g.dwpf
    for h in (1,3,6): x[f"{pre}ts{h}"] = g.ts.rolling(h, min_periods=1).max()
    return x

X = feats(a, "")
for st in ("SARF","SARE","SGES"):
    X = X.join(feats(load(st)[0], st+"_"))
X["month"] = X.index.month; X["hour"] = X.index.hour
future = pd.concat([a.w.shift(-h) for h in (1,2,3)], axis=1)
y = (future.max(axis=1) >= 60).astype(int)
ok = future.notna().any(axis=1) & X.p.notna() & (a.w.fillna(0) < 60)
tr = ok & (X.index < "2020-01-01"); te = ok & (X.index >= "2020-01-01")
m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.03, max_depth=3, min_samples_leaf=200, random_state=0)
m.fit(X[tr], y[tr])
p = pd.Series(m.predict_proba(X[te])[:,1], index=X[te].index)
yt = y[te]
print(f"обучение {tr.sum()} часов, проверка {te.sum()} часов 2020-2026; доля опасных часов {yt.mean():.4f}")
print(f"AUC {roc_auc_score(yt,p):.3f}; средняя точность {average_precision_score(yt,p):.3f}")
big = []
for t, v in a.loc["2020":].w[a.loc["2020":].w >= 60].items():
    if not big or t - big[-1] > pd.Timedelta("6h"): big.append(t)
years = (p.index.max() - p.index.min()).days / 365.25
simple = a.ts.reindex(p.index).fillna(0) == 1
def report(alarm, name):
    al = p.index[alarm.values]
    hit = sum(any(t-pd.Timedelta("3h") <= s < t for s in al) for t in big)
    starts = [s for i, s in enumerate(al) if i == 0 or s - al[i-1] > pd.Timedelta("3h")]
    ends = [next((al[j-1] for j in range(list(al).index(s)+1, len(al)) if al[j]-al[j-1] > pd.Timedelta("3h")), al[-1]) for s in starts]
    good = sum(any(s < t <= e+pd.Timedelta("3h") for t in big) for s, e in zip(starts, ends))
    print(f"{name}: тревог в год {len(starts)/years:.0f}, поймано ударов {hit} из {len(big)}, оправдалось тревог {100*good/max(len(starts),1):.0f}%")
report(simple, "простое правило 'сейчас гроза'")
for q in (0.99, 0.97, 0.93):
    report(p >= p.quantile(q), f"модель, порог верхние {100*(1-q):.0f}% часов")
n8 = p.loc["2026-12-08 18:00":"2026-12-09 01:00"]
print("8 декабря (время местное), оценка и во сколько раз выше обычной:")
for t, v in n8.items(): print((t-pd.Timedelta("3h")).strftime("%H:%M"), f"{v:.3f}", f"x{v/yt.mean():.0f}", "порог 3%" if v >= p.quantile(0.97) else "")
