#!/usr/bin/env python3
"""Лента Telegram для Clima Paraguay.
Раз в 5 минут: 1) новые официальные предупреждения DMH, 2) наблюдаемый ветер от 50 км/ч на станциях DMH,
3) раз в день короткий прогноз по Асунсьону и ключевым городам. Тексты на испанском.
Токен и чат читаются из окружения (/etc/meteo/env); TG_CHANNEL (например @climaparaguay) имеет приоритет над TG_CHAT."""
import json, os, sys, time, html, pathlib, datetime as dt
import urllib.request, urllib.parse
from zoneinfo import ZoneInfo

TOKEN = os.environ.get("TG_TOKEN", "")
CHAT = os.environ.get("TG_CHANNEL") or os.environ.get("TG_CHAT", "")
ADMIN = os.environ.get("TG_CHAT", "")
WEB = os.environ.get("SITE_URL", "https://climaparaguay.org")
WWW = pathlib.Path("/var/www/meteo")
STATE = pathlib.Path("/var/meteo/data/tgfeed.json")
TZ = ZoneInfo("America/Asuncion")
WIND_KMH = 50
FORECAST_FROM = (6, 30)

CITIES = [("Asunción", -25.2637, -57.5759), ("Ciudad del Este", -25.5097, -54.6111), ("Encarnación", -27.3306, -55.8667),
          ("Pedro Juan Caballero", -22.5472, -55.7333), ("Concepción", -23.4064, -57.4344), ("Filadelfia", -22.35, -60.0333),
          ("Villarrica", -25.75, -56.4333), ("Pilar", -26.8667, -58.3)]
WC = {0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado", 3: "nublado", 45: "niebla", 48: "niebla", 51: "llovizna", 53: "llovizna", 55: "llovizna intensa",
      61: "lluvia débil", 63: "lluvia", 65: "lluvia fuerte", 80: "chubascos", 81: "chubascos", 82: "chubascos fuertes", 95: "tormentas", 96: "tormentas con granizo", 99: "tormentas con granizo"}


def load(p, default):
    try:
        return json.loads(pathlib.Path(p).read_text())
    except Exception:
        return default


def get(url, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            print("retry", k, type(e).__name__, str(e)[:80], flush=True)
            time.sleep(5 * (k + 1))
    return None


def send(text, chat=None):
    chat = chat or CHAT
    if not TOKEN or not chat:
        print("sin token o chat"); return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true"}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot" + TOKEN + "/sendMessage", data=data), timeout=30) as r:
            return json.load(r).get("ok", False)
    except Exception as e:
        print("send error", type(e).__name__, str(e)[:120], flush=True)
        if chat != ADMIN and ADMIN:
            try:
                d2 = urllib.parse.urlencode({"chat_id": ADMIN, "text": "No pude publicar en el canal (" + str(chat) + "): " + str(e)[:100]}).encode()
                urllib.request.urlopen(urllib.request.Request("https://api.telegram.org/bot" + TOKEN + "/sendMessage", data=d2), timeout=30)
            except Exception:
                pass
        return False


def e(x):
    return html.escape(str(x), quote=False)


def tail(extra=""):
    return "\n\n" + extra + '<a href="' + WEB + '">Mapa y pronóstico: climaparaguay.org</a>'


def do_avisos(st):
    seen = st.setdefault("avisos", {})
    j = load(WWW / "avisos.json", {})
    n = 0
    for a in j.get("avisos", []):
        if not a.get("active"):
            continue
        key = (a.get("fecha", "") + " " + a.get("hora", "") + " " + a.get("fenomeno", ""))[:120]
        if key in seen:
            continue
        deps = a.get("deps_text", "").split("-->")[0].strip().rstrip(".")
        m = "🚨 <b>AVISO OFICIAL DE LA DMH</b>\n\n<b>" + e(a.get("fenomeno", "")) + "</b>\n\n" + e(a.get("resumen", "")) + "\n\n"
        m += "📍 <b>Zona:</b> " + e(a.get("zona", "")) + "\n🗺 <b>Departamentos:</b> " + e(deps) + "\n🕒 Emitido: " + e(a.get("fecha", "")) + " " + e(a.get("hora", "")) + " (hora de Paraguay)"
        m += tail('Fuente: <a href="https://www.meteorologia.gov.py/avisos/">Dirección de Meteorología e Hidrología</a>\n')
        if send(m):
            seen[key] = time.time(); n += 1
    for k in [k for k, t in seen.items() if time.time() - t > 7 * 86400]:
        del seen[k]
    return n


def do_wind(st):
    last = st.setdefault("wind", {})
    j = load(WWW / "now.json", {})
    now = time.time(); hits = []
    for s in j.get("stations", []):
        w = s.get("w")
        if w is None or not s.get("utc"):
            continue
        try:
            t = dt.datetime.strptime(s["utc"], "%Y-%m-%dT%H:%M:%S%z").timestamp()
        except Exception:
            continue
        kmh = w * 3.6
        if now - t > 3600 or kmh < WIND_KMH:
            continue
        if now - last.get(s["id"], 0) < 3 * 3600:
            continue
        hits.append((kmh, s))
    if not hits:
        return 0
    hits.sort(key=lambda x: -x[0])
    m = "🌬 <b>Viento fuerte observado</b> (estaciones de la DMH, última hora)\n\n"
    for kmh, s in hits[:8]:
        m += "• " + e(s.get("ciudad") or s.get("nombre")) + ": <b>" + str(round(kmh)) + " km/h</b>\n"
    m += tail("Son datos medidos, no una predicción.\n")
    if send(m):
        for _, s in hits:
            last[s["id"]] = now
        return len(hits)
    return 0


def do_forecast(st):
    now = dt.datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    if st.get("forecast_day") == today or (now.hour, now.minute) < FORECAST_FROM:
        return 0
    q = {"latitude": ",".join(str(c[1]) for c in CITIES), "longitude": ",".join(str(c[2]) for c in CITIES),
         "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_gusts_10m_max,uv_index_max",
         "hourly": "cape,precipitation", "forecast_days": 1, "timezone": "America/Asuncion", "wind_speed_unit": "kmh"}
    j = get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))
    if not j:
        return 0
    if isinstance(j, dict):
        j = [j]
    days = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    months = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    m = "🌤 <b>Pronóstico de hoy, " + days[now.weekday()] + " " + str(now.day) + " de " + months[now.month - 1] + "</b>\n"
    watch = []
    for (name, _, _), it in zip(CITIES, j):
        d = it["daily"]
        code = d["weather_code"][0]; tx = d["temperature_2m_max"][0]; tn = d["temperature_2m_min"][0]
        pp = d["precipitation_probability_max"][0] or 0; mm = d["precipitation_sum"][0] or 0; g = d["wind_gusts_10m_max"][0] or 0
        uv = d["uv_index_max"][0] or 0
        cape = max([x or 0 for x in it["hourly"]["cape"][:24]] or [0])
        txt = WC.get(code, "variable")
        line = "\n<b>" + e(name) + "</b>: " + txt + ", " + str(round(tn)) + "–" + str(round(tx)) + " °C"
        if pp >= 30:
            line += ", lluvia " + str(round(pp)) + "%" + (" (" + str(round(mm, 1)) + " mm)" if mm >= 0.5 else "")
        m += line
        if pp >= 60 and cape >= 1000:
            watch.append(name + ": riesgo de tormentas (lluvia " + str(round(pp)) + "%)")
        elif pp >= 70 or mm >= 15:
            watch.append(name + ": lluvia " + ("abundante, " + str(round(mm)) + " mm" if mm >= 15 else "probable"))
        if g >= 60:
            watch.append(name + ": ráfagas de hasta " + str(round(g)) + " km/h")
        if tx >= 37:
            watch.append(name + ": calor fuerte, máxima " + str(round(tx)) + " °C")
        if tn <= 5:
            watch.append(name + ": frío, mínima " + str(round(tn)) + " °C")
        if uv >= 11:
            watch.append(name + ": radiación UV extrema")
    if watch:
        m += "\n\n⚠️ <b>A tener en cuenta</b>\n" + "\n".join("• " + e(w) for w in watch[:8])
    else:
        m += "\n\n✅ Sin señales de riesgo destacables para hoy."
    m += tail("Pronóstico de modelo (Open-Meteo); los avisos oficiales vienen de la DMH.\n")
    if send(m):
        st["forecast_day"] = today
        return 1
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        print("test:", send("✅ Clima Paraguay: el bot está conectado. Aquí llegarán los avisos oficiales, alertas de viento y el pronóstico del día." + tail(), ADMIN or CHAT)); return
    st = load(STATE, {})
    first = not st
    a = do_avisos(st); w = do_wind(st); f = do_forecast(st)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp"); tmp.write_text(json.dumps(st)); tmp.replace(STATE)
    print("ok avisos", a, "viento", w, "pronóstico", f, "primera" if first else "")


if __name__ == "__main__":
    main()
