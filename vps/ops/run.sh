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
echo "=== done ==="
