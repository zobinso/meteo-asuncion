#!/usr/bin/env bash
# Запуск на свежем Ubuntu 24.04 от root:  bash bootstrap.sh [домен]
set -euo pipefail
DOMAIN="${1:-}"
REPO="https://github.com/zobinso/meteo-asuncion.git"
apt-get update -y && DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv python3-pip git curl ufw fail2ban unattended-upgrades caddy sqlite3
id meteo &>/dev/null || useradd -m -s /bin/bash meteo
mkdir -p /opt/meteo /var/meteo/data /var/www/meteo /etc/meteo
[ -d /opt/meteo/repo/.git ] || git clone --depth 50 "$REPO" /opt/meteo/repo
chown -R meteo:meteo /opt/meteo /var/meteo /var/www/meteo
if [ ! -f /etc/meteo/env ]; then
  read -rp "Telegram bot token (Enter чтобы пропустить): " TG; read -rp "Telegram chat id: " CH; read -rp "healthchecks.io URL (необязательно): " HC
  printf 'TG_TOKEN=%s\nTG_CHAT=%s\nHC_URL=%s\n' "$TG" "$CH" "$HC" > /etc/meteo/env; chmod 600 /etc/meteo/env
fi
install_unit() { # имя, команда, период
cat > /etc/systemd/system/meteo-$1.service <<U
[Unit]
Description=meteo $1
[Service]
Type=oneshot
User=meteo
EnvironmentFile=/etc/meteo/env
WorkingDirectory=/opt/meteo/repo
ExecStart=$2
U
cat > /etc/systemd/system/meteo-$1.timer <<U
[Unit]
Description=meteo $1 timer
[Timer]
OnBootSec=1min
OnUnitActiveSec=$3
AccuracySec=1s
[Install]
WantedBy=timers.target
U
}
P=/usr/bin/python3; B=/opt/meteo/repo/vps/bin
install_unit deploy   "/usr/bin/git -C /opt/meteo/repo pull -q --ff-only" 5min
install_unit dmh      "$P $B/collect_live.py dmh" 5min
install_unit aviation "$P $B/collect_live.py aviation" 10min
install_unit smn      "$P $B/collect_live.py smn" 1h
install_unit watchdog "$P $B/collect_live.py watchdog" 5min
python3 -m venv /opt/meteo/venv && /opt/meteo/venv/bin/pip install -q numpy h5netcdf h5py
chown -R meteo:meteo /opt/meteo
goes_unit() { # имя, команда, минуты
cat > /etc/systemd/system/meteo-$1.service <<U
[Unit]
Description=meteo $1
[Service]
Type=oneshot
User=meteo
EnvironmentFile=/etc/meteo/env
WorkingDirectory=/opt/meteo/repo
ExecStart=$2
TimeoutStartSec=480
U
cat > /etc/systemd/system/meteo-$1.timer <<U
[Unit]
Description=meteo $1 timer
[Timer]
OnCalendar=*:$3
AccuracySec=1s
[Install]
WantedBy=timers.target
U
}
goes_unit glm "/opt/meteo/venv/bin/python $B/collect_goes.py glm" "02,12,22,32,42,52"
goes_unit abi "/opt/meteo/venv/bin/python $B/collect_goes.py abi" "04,14,24,34,44,54"
systemctl daemon-reload
for u in deploy dmh aviation smn watchdog glm abi; do systemctl enable --now meteo-$u.timer; done
ufw allow 22/tcp; ufw allow 80/tcp; ufw allow 443/tcp; ufw --force enable
cat > /etc/caddy/Caddyfile <<C
${DOMAIN:-:80} {
  root * /var/www/meteo
  file_server
  header Cache-Control "no-cache"
}
C
systemctl reload caddy || systemctl restart caddy
echo "Готово. Проверка: systemctl list-timers 'meteo-*'; journalctl -u meteo-dmh -n 20"
#!/usr/bin/env bash
# Запуск на свежем Ubuntu 24.04 от root:  bash bootstrap.sh [домен]
set -euo pipefail
DOMAIN="${1:-}"
REPO="https://github.com/zobinso/meteo-asuncion.git"
apt-get update -y && DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-venv git curl ufw fail2ban unattended-upgrades caddy sqlite3
id meteo &>/dev/null || useradd -m -s /bin/bash meteo
mkdir -p /opt/meteo /var/meteo/data /var/www/meteo /etc/meteo
[ -d /opt/meteo/repo/.git ] || git clone --depth 50 "$REPO" /opt/meteo/repo
chown -R meteo:meteo /opt/meteo /var/meteo /var/www/meteo
if [ ! -f /etc/meteo/env ]; then
  read -rp "Telegram bot token (Enter чтобы пропустить): " TG; read -rp "Telegram chat id: " CH; read -rp "healthchecks.io URL (необязательно): " HC
  printf 'TG_TOKEN=%s\nTG_CHAT=%s\nHC_URL=%s\n' "$TG" "$CH" "$HC" > /etc/meteo/env; chmod 600 /etc/meteo/env
fi
install_unit() { # имя, команда, период
cat > /etc/systemd/system/meteo-$1.service <<U
[Unit]
Description=meteo $1
[Service]
Type=oneshot
User=meteo
EnvironmentFile=/etc/meteo/env
WorkingDirectory=/opt/meteo/repo
ExecStart=$2
U
cat > /etc/systemd/system/meteo-$1.timer <<U
[Unit]
Description=meteo $1 timer
[Timer]
OnBootSec=1min
OnUnitActiveSec=$3
AccuracySec=1s
[Install]
WantedBy=timers.target
U
}
P=/usr/bin/python3; B=/opt/meteo/repo/vps/bin
install_unit deploy   "/usr/bin/git -C /opt/meteo/repo pull -q --ff-only" 5min
install_unit dmh      "$P $B/collect_live.py dmh" 5min
install_unit aviation "$P $B/collect_live.py aviation" 10min
install_unit smn      "$P $B/collect_live.py smn" 1h
install_unit watchdog "$P $B/collect_live.py watchdog" 5min
systemctl daemon-reload
for u in deploy dmh aviation smn watchdog; do systemctl enable --now meteo-$u.timer; done
ufw allow 22/tcp; ufw allow 80/tcp; ufw allow 443/tcp; ufw --force enable
cat > /etc/caddy/Caddyfile <<C
${DOMAIN:-:80} {
  root * /var/www/meteo
  file_server
  header Cache-Control "no-cache"
}
C
systemctl reload caddy || systemctl restart caddy
echo "Готово. Проверка: systemctl list-timers 'meteo-*'; journalctl -u meteo-dmh -n 20"
