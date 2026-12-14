#!/bin/bash
# ops: включение сайта Clima Paraguay (по IP сразу, по домену когда он заработает) + прогресс загрузки истории
cd /opt/meteo/repo
echo "== сайт"
ln -sf /opt/meteo/repo/site/index.html /var/www/meteo/index.html
ls -l /var/www/meteo/index.html /var/www/meteo/now.json 2>&1
namei -m /opt/meteo/repo/site/index.html | tail -4
[ -f /etc/caddy/Caddyfile.orig ] || cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.orig
cat > /etc/caddy/Caddyfile.new <<'EOF'
http://85.208.157.180 {
	root * /var/www/meteo
	encode gzip
	file_server
	header Cache-Control "no-cache"
}
climaparaguay.com.py, www.climaparaguay.com.py {
	root * /var/www/meteo
	@priv path /ops.txt /diag*
	respond @priv 404
	encode gzip
	file_server
	header Cache-Control "no-cache"
}
EOF
if caddy validate --config /etc/caddy/Caddyfile.new --adapter caddyfile >/dev/null 2>&1; then
  cp /etc/caddy/Caddyfile.new /etc/caddy/Caddyfile && systemctl reload caddy && echo "caddy: конфиг применён"
else
  echo "caddy: конфиг НЕ прошёл проверку, оставил старый"; caddy validate --config /etc/caddy/Caddyfile.new --adapter caddyfile 2>&1 | tail -5
fi
sleep 4
systemctl is-active caddy
curl -s -o /dev/null -w "главная по IP: http %{http_code}, %{size_download} байт\n" -H "Host: 85.208.157.180" http://127.0.0.1/
curl -s -o /dev/null -w "now.json: http %{http_code}\n" -H "Host: 85.208.157.180" http://127.0.0.1/now.json
echo "== история"
systemctl list-units 'meteo-bf-*' --no-pager | head -5
du -sh /var/meteo/data/smn /var/meteo/data/reanalysis 2>&1
echo "файлов smn: $(ls /var/meteo/data/smn | wc -l)"
journalctl -u meteo-bf-smn -u meteo-bf-openmeteo -n 4 --no-pager 2>&1 | cut -c1-200
echo "== caddy"
journalctl -u caddy -n 6 --no-pager 2>&1 | cut -c1-220
