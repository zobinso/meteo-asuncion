#!/bin/bash
# ops v4: сборщик официальных авизо DMH + границы департаментов + git safe.directory
echo "=== $(date -u +%FT%TZ) ops start ==="
set -u
git config --global --add safe.directory /opt/meteo/repo 2>/dev/null
sudo -u meteo git config --global --add safe.directory /opt/meteo/repo 2>/dev/null
ln -sf /opt/meteo/repo/site/deps.geojson /var/www/meteo/deps.geojson
mkdir -p /var/meteo/data/avisos && chown -R meteo:meteo /var/meteo/data/avisos
cat > /etc/systemd/system/meteo-avisos.service <<'EOF'
[Unit]
Description=DMH official warnings collector
After=network-online.target
[Service]
Type=oneshot
User=meteo
ExecStart=/usr/bin/python3 /opt/meteo/repo/vps/bin/collect_avisos.py
TimeoutStartSec=120
EOF
cat > /etc/systemd/system/meteo-avisos.timer <<'EOF'
[Unit]
Description=DMH warnings every 10 minutes
[Timer]
OnCalendar=*:0/10
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now meteo-avisos.timer
systemctl start meteo-avisos.service
sleep 8
journalctl -u meteo-avisos.service --no-pager -n 8 | cut -c1-700
echo "--- avisos.json ---"
cat /var/www/meteo/avisos.json 2>&1 | head -c 1500; echo
ls -l /var/www/meteo/deps.geojson /var/www/meteo/avisos.json
curl -s -o /dev/null -w "deps via domain: %{http_code}\n" https://climaparaguay.org/deps.geojson
curl -s -o /dev/null -w "avisos via domain: %{http_code}\n" https://climaparaguay.org/avisos.json
git -C /opt/meteo/repo log --oneline -3
echo "=== done ==="
