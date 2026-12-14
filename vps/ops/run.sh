#!/bin/bash
# ops: таблица бурь (METAR), журнал прогнозов (таймеры), прогресс загрузки истории
cd /opt/meteo/repo
mkdir -p /var/meteo/data/forecast_log /var/meteo/data/models /var/meteo/data/events /var/meteo/data/metar_history
chown -R meteo: /var/meteo/data/forecast_log /var/meteo/data/models /var/meteo/data/events /var/meteo/data/metar_history
echo "== таблица бурь (METAR)"
systemctl is-active --quiet meteo-ev || systemd-run --unit=meteo-ev --uid=meteo --working-directory=/opt/meteo/repo /usr/bin/python3 vps/bin/metar_events.py
echo "== журнал прогнозов: таймеры"
touch /var/meteo/data/forecast_log/log.jsonl; chown meteo: /var/meteo/data/forecast_log/log.jsonl
chattr +a /var/meteo/data/forecast_log/log.jsonl 2>&1 && echo "лог только для дозаписи (chattr +a)"
cat > /etc/systemd/system/meteo-fclog.service <<'EOF'
[Unit]
Description=meteo forecast log issue
[Service]
Type=oneshot
User=meteo
WorkingDirectory=/opt/meteo/repo
ExecStart=/usr/bin/python3 vps/bin/forecast_log.py issue
EOF
cat > /etc/systemd/system/meteo-fclog.timer <<'EOF'
[Unit]
Description=meteo forecast log hourly
[Timer]
OnCalendar=*-*-* *:05:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
EOF
cat > /etc/systemd/system/meteo-anchor.service <<'EOF'
[Unit]
Description=meteo forecast log anchor
[Service]
Type=oneshot
User=meteo
WorkingDirectory=/opt/meteo/repo
EnvironmentFile=-/etc/meteo/env
ExecStart=/usr/bin/python3 vps/bin/forecast_log.py anchor
EOF
cat > /etc/systemd/system/meteo-anchor.timer <<'EOF'
[Unit]
Description=meteo forecast log daily anchor
[Timer]
OnCalendar=*-*-* 12:10:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now meteo-fclog.timer meteo-anchor.timer 2>&1 | tail -2
systemctl list-timers 'meteo-fclog*' 'meteo-anchor*' --no-pager | head -4
echo "== загрузка событий"
sleep 15
journalctl -u meteo-ev -n 8 --no-pager 2>&1 | cut -c1-200
ls /var/meteo/data/metar_history 2>/dev/null | wc -l
echo "== история SMN / reanalysis"
systemctl list-units 'meteo-bf-*' --no-pager | head -4
du -sh /var/meteo/data/smn /var/meteo/data/reanalysis 2>&1
echo "файлов smn: $(ls /var/meteo/data/smn | wc -l)"
journalctl -u meteo-bf-smn -n 2 --no-pager 2>&1 | cut -c1-160
