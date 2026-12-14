#!/bin/bash
# ops: сетка модели + приём отметок людей + прокси /api в Caddy
echo "=== $(date -u +%FT%TZ) ops start ==="
set -u
cat > /etc/systemd/system/meteo-grid.service <<'EOF'
[Unit]
Description=Model grid for the map (Open-Meteo ECMWF)
After=network-online.target
[Service]
Type=oneshot
User=meteo
ExecStart=/usr/bin/python3 /opt/meteo/repo/vps/bin/collect_grid.py
TimeoutStartSec=900
EOF
cat > /etc/systemd/system/meteo-grid.timer <<'EOF'
[Unit]
Description=Model grid every 4 hours
[Timer]
OnCalendar=*-*-* 00/4:20:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
EOF
cat > /etc/systemd/system/meteo-reports.service <<'EOF'
[Unit]
Description=Crowd weather reports API
After=network.target
[Service]
User=meteo
ExecStart=/usr/bin/python3 /opt/meteo/repo/vps/bin/reports_api.py
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
EOF
mkdir -p /var/meteo/data/reports && chown -R meteo:meteo /var/meteo/data/reports
systemctl daemon-reload
systemctl enable --now meteo-grid.timer meteo-reports.service
systemctl restart meteo-reports.service
systemctl start --no-block meteo-grid.service

# Caddy: /api/* -> 127.0.0.1:8787 (вставка после каждой строки root * ..., с откатом)
C=/etc/caddy/Caddyfile
cp -n $C $C.pre-api
if ! grep -q "127.0.0.1:8787" $C; then
  cp $C $C.bak-api
  python3 - <<'PY'
import re
p="/etc/caddy/Caddyfile"
s=open(p).read().split("\n")
out=[]
n=0
for ln in s:
    out.append(ln)
    if re.match(r"^\s*root\s+\*\s", ln):
        ind=re.match(r"^\s*", ln).group(0)
        out.append(ind+"reverse_proxy /api/* 127.0.0.1:8787")
        n+=1
open(p,"w").write("\n".join(out))
print("inserted", n)
PY
  if caddy validate --config $C --adapter caddyfile >/tmp/cv.txt 2>&1; then
    systemctl reload caddy && echo "caddy reload ok"
  else
    cat /tmp/cv.txt | tail -5; cp $C.bak-api $C; echo "caddy ROLLBACK"
  fi
fi
echo "--- Caddyfile ---"; cat $C

echo "--- ждём первую сетку (до 4 мин) ---"
for i in $(seq 1 24); do
  sleep 10
  if systemctl is-active --quiet meteo-grid.service; then continue; fi
  break
done
journalctl -u meteo-grid.service --no-pager -n 15 | cut -c1-200
ls -l /var/www/meteo/grid.json 2>&1
head -c 200 /var/www/meteo/grid.json 2>/dev/null; echo
echo "--- reports ---"
systemctl is-active meteo-reports.service
curl -s 127.0.0.1:8787/api/reports; echo
curl -s -H "Host: climaparaguay.org" http://127.0.0.1/api/reports; echo
curl -sk https://climaparaguay.org/api/reports | head -c 200; echo
curl -s -o /dev/null -w "grid via domain: %{http_code} %{size_download}\n" https://climaparaguay.org/grid.json

# ---- v3: статические файлы, SEO, og.png, SMN ----
for f in py.geojson; do ln -sf /opt/meteo/repo/site/$f /var/www/meteo/$f; done
cat > /var/www/meteo/robots.txt <<'EOF'
User-agent: *
Allow: /
Disallow: /api/
Sitemap: https://climaparaguay.org/sitemap.xml
EOF
cat > /var/www/meteo/sitemap.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://climaparaguay.org/</loc><changefreq>hourly</changefreq><priority>1.0</priority></url>
<url><loc>https://climaparaguay.org/estado.html</loc><changefreq>hourly</changefreq><priority>0.3</priority></url>
</urlset>
EOF
chown meteo:meteo /var/www/meteo/robots.txt /var/www/meteo/sitemap.xml 2>/dev/null
if [ ! -s /var/www/meteo/og.png ]; then
  python3 -c "import PIL" 2>/dev/null || apt-get install -y -qq python3-pil fonts-dejavu-core >/dev/null 2>&1
  python3 - <<'PY'
from PIL import Image, ImageDraw, ImageFont
W,H=1200,630
im=Image.new("RGB",(W,H),(11,16,24))
d=ImageDraw.Draw(im)
for y in range(H):
    c=int(11+22*y/H); d.line([(0,y),(W,y)],fill=(c,c+6,c+16))
# капля в цветах флага
S=4; w,h=240,300
m=Image.new("L",(w*S,h*S),0); md=ImageDraw.Draw(m)
md.ellipse([0,h*S*0.40,w*S,h*S],fill=255)
md.polygon([(w*S/2,0),(w*S*0.06,h*S*0.62),(w*S*0.94,h*S*0.62)],fill=255)
m=m.resize((w,h),Image.LANCZOS)
fl=Image.new("RGB",(w,h),(255,255,255)); fd=ImageDraw.Draw(fl)
fd.rectangle([0,0,w,int(h*0.43)],fill=(213,43,30)); fd.rectangle([0,int(h*0.70),w,h],fill=(0,56,168))
im.paste(fl,(110,150),m)
try:
    fb=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",104)
    fs=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",42)
except Exception:
    fb=fs=ImageFont.load_default()
d.text((400,215),"Clima Paraguay",font=fb,fill=(232,238,247))
d.text((404,350),"Pronóstico del tiempo y alertas de tormenta",font=fs,fill=(140,156,178))
d.text((404,410),"climaparaguay.org",font=fs,fill=(92,200,255))
im.save("/var/www/meteo/og.png")
print("og.png ok")
PY
  chown meteo:meteo /var/www/meteo/og.png 2>/dev/null
fi
ls -l /var/www/meteo/og.png /var/www/meteo/robots.txt /var/www/meteo/sitemap.xml /var/www/meteo/py.geojson 2>&1
curl -s -o /dev/null -w "og via domain: %{http_code} %{size_download}\n" https://climaparaguay.org/og.png
curl -s -o /dev/null -w "geojson via domain: %{http_code} %{size_download}\n" https://climaparaguay.org/py.geojson

echo "--- SMN проба ---"
curl -s -A "meteo-asuncion/1.0" "https://ssl.smn.gob.ar/dpd/descarga_opendata.php?file=observaciones/datohorario20261101.txt" | head -c 400 | cat -A | head -8
git -C /opt/meteo/repo log --oneline -3
if ! systemctl is-active --quiet meteo-bf-smn; then
  systemd-run --unit=meteo-bf-smn --uid=meteo --setenv=METEO_DATA=/var/meteo/data /usr/bin/python3 /opt/meteo/repo/vps/bin/backfill.py smn 2>&1 | tail -2
fi
sleep 45
journalctl -u meteo-bf-smn --no-pager -n 8 | cut -c1-160
ls /var/meteo/data/smn 2>/dev/null | wc -l
echo "=== done ==="
