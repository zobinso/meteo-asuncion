#!/bin/bash
# v8 (includes v6, v7): Telegram feed units (token stays in /etc/meteo/env), grid check
cat > /etc/systemd/system/meteo-tg.service <<'EOF'
[Unit]
Description=Clima Paraguay Telegram feed
[Service]
Type=oneshot
User=meteo
EnvironmentFile=/etc/meteo/env
ExecStart=/usr/bin/python3 /opt/meteo/repo/vps/bin/tg_feed.py
EOF
cat > /etc/systemd/system/meteo-tg.timer <<'EOF'
[Unit]
Description=Telegram feed every 5 minutes
[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
[Install]
WantedBy=timers.target
EOF
mkdir -p /var/meteo/data && chown meteo:meteo /var/meteo/data 2>/dev/null
systemctl daemon-reload
systemctl enable --now meteo-tg.timer 2>&1 | tail -1
echo "--- test message"
sudo -u meteo bash -c 'set -a; . /etc/meteo/env; set +a; /usr/bin/python3 /opt/meteo/repo/vps/bin/tg_feed.py --test' 2>&1 | tail -3
echo "--- first run"
systemctl start meteo-tg.service 2>&1 | tail -2
journalctl -u meteo-tg.service -n 8 --no-pager 2>&1 | tail -8
echo "--- grid cape"
python3 -c "import json;g=json.load(open('/var/www/meteo/grid.json'));print('cape' in g, g['updated'])"

echo "--- alerts log"
cat > /etc/systemd/system/meteo-alerts.service <<'EOF'
[Unit]
Description=Clima Paraguay alerts log
[Service]
Type=oneshot
User=meteo
ExecStart=/usr/bin/python3 /opt/meteo/repo/vps/bin/alerts_log.py
EOF
cat > /etc/systemd/system/meteo-alerts.timer <<'EOF'
[Unit]
Description=Alerts log every 5 minutes
[Timer]
OnBootSec=1min
OnUnitActiveSec=5min
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now meteo-alerts.timer 2>&1 | tail -1
systemctl start meteo-alerts.service 2>&1 | tail -2
journalctl -u meteo-alerts.service -n 4 --no-pager 2>&1 | tail -4
ls -la /var/www/meteo/alerts.json

echo "--- climate norms (background)"
if [ ! -f /var/www/meteo/norms.json ] && ! systemctl is-active --quiet meteo-norms.service; then
  systemd-run --unit=meteo-norms --uid=meteo --gid=meteo /usr/bin/python3 /opt/meteo/repo/vps/bin/climate_norms.py 2>&1 | tail -1
fi
journalctl -u meteo-norms.service -n 5 --no-pager 2>&1 | tail -5
ls -la /var/www/meteo/norms.json 2>&1
