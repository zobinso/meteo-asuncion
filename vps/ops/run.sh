#!/bin/bash
# v18: switch services, deploy and ops to the private repo; auto-rollback on failure
set -u
TS=$(date +%s); BK=/root/unit-bak-$TS; mkdir -p $BK
echo "--- date"; date -u
export GIT_SSH_COMMAND="ssh -i /root/.ssh/meteo_priv -o IdentitiesOnly=yes -o UserKnownHostsFile=/root/.ssh/known_hosts"
echo "--- priv pull"; git -C /opt/meteo/priv pull -q --ff-only 2>&1; git -C /opt/meteo/priv log --oneline -2
chown -R meteo:meteo /opt/meteo/priv/vps
echo "--- relative site/repo refs in code"; grep -n "site/\|/repo" /opt/meteo/priv/vps/bin/*.py | cut -c1-150 | head -20
cp /etc/systemd/system/meteo-*.service $BK/; cp /usr/local/bin/meteo-ops.sh $BK/

cat > /usr/local/bin/meteo-deploy.sh <<'EOF'
#!/bin/bash
export GIT_SSH_COMMAND="ssh -i /root/.ssh/meteo_priv -o IdentitiesOnly=yes -o UserKnownHostsFile=/root/.ssh/known_hosts"
mkdir -p /var/lib/meteo-ops
runuser -u meteo -- git -C /opt/meteo/repo pull -q --ff-only
git -C /opt/meteo/priv pull -q --ff-only
chown -R meteo:meteo /opt/meteo/priv/vps
err=""
for f in /opt/meteo/priv/vps/bin/*.py; do
  python3 -B -c "import sys;compile(open(sys.argv[1],encoding='utf-8').read(),sys.argv[1],'exec')" "$f" 2>&1 || err="$err $(basename $f)"
done
(cd /opt/meteo/priv/vps/bin && python3 -B -c "import collect, collect_live" 2>&1) || err="$err import-check"
if [ -n "$err" ]; then
  k=$(echo "$err" | sha256sum | cut -c1-16)
  if [ "$k" != "$(cat /var/lib/meteo-ops/deploy_err 2>/dev/null)" ]; then
    echo "$k" > /var/lib/meteo-ops/deploy_err
    set -a; . /etc/meteo/env; set +a
    curl -s -m 20 "https://api.telegram.org/bot$TG_TOKEN/sendMessage" --data-urlencode "chat_id=$TG_CHAT" --data-urlencode "text=meteo deploy: ошибка в коде:$err" > /dev/null
  fi
else
  rm -f /var/lib/meteo-ops/deploy_err
fi
exit 0
EOF
chmod 755 /usr/local/bin/meteo-deploy.sh

for u in /etc/systemd/system/meteo-*.service; do
  case $u in */meteo-deploy.service) continue;; esac
  sed -i 's#/opt/meteo/repo/vps#/opt/meteo/priv/vps#g; s#^WorkingDirectory=/opt/meteo/repo$#WorkingDirectory=/opt/meteo/priv#' $u
done
cat > /etc/systemd/system/meteo-deploy.service <<'EOF'
[Unit]
Description=meteo deploy
[Service]
Type=oneshot
ExecStart=/usr/local/bin/meteo-deploy.sh
EOF
systemctl daemon-reload

rollback() {
  echo "!!! ROLLBACK"; cp $BK/meteo-*.service /etc/systemd/system/; cp $BK/meteo-ops.sh /usr/local/bin/meteo-ops.sh
  systemctl daemon-reload; systemctl restart meteo-reports.service
}
echo "--- static check"; bad=0
for u in /etc/systemd/system/meteo-*.service; do
  wd=$(grep -m1 '^WorkingDirectory=' $u | cut -d= -f2)
  for w in $(grep '^ExecStart=' $u | sed 's/^ExecStart=//'); do
    case $w in vps/*) p=$wd/$w;; /opt/meteo/priv/*) p=$w;; *) continue;; esac
    [ -f "$p" ] || { echo "MISSING $u $p"; bad=1; }
  done
done
[ $bad = 1 ] && { rollback; echo "# aborted"; exit 1; }

echo "--- tests"; fail=0
for s in dmh aviation watchdog alerts avisos fclog; do
  timeout 150 systemctl start meteo-$s.service > /dev/null 2>&1
  st=$(systemctl is-failed meteo-$s.service); echo "test $s: $st"; [ "$st" = failed ] && fail=1
done
systemctl restart meteo-reports.service; sleep 3
st=$(systemctl is-active meteo-reports.service); echo "test reports: $st"; [ "$st" = active ] || fail=1
[ $fail = 1 ] && { rollback; echo "# rolled back"; exit 1; }

cat > /tmp/ops.new <<'EOF'
#!/bin/bash
mkdir -p /var/lib/meteo-ops
for slot in priv pub; do
  if [ $slot = priv ]; then f=/opt/meteo/priv/vps/ops/run.sh; else f=/opt/meteo/repo/ops/run.sh; fi
  [ -f "$f" ] || continue
  h=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$h" = "$(cat /var/lib/meteo-ops/last_$slot 2>/dev/null)" ] && continue
  echo "$h" > /var/lib/meteo-ops/last_$slot
  { echo "# $slot $(date -u) $h"; timeout 600 bash "$f" 2>&1; echo "# exit $?"; } | sed -E 's/bot[0-9]+:[A-Za-z0-9_-]+/bot<hidden>/g' > /var/www/meteo/ops.txt
done
EOF
chmod 755 /tmp/ops.new; mv /tmp/ops.new /usr/local/bin/meteo-ops.sh
sha256sum /opt/meteo/priv/vps/ops/run.sh | cut -d' ' -f1 > /var/lib/meteo-ops/last_priv
systemctl start meteo-deploy.service; echo "deploy: $(systemctl is-failed meteo-deploy.service)"
echo "--- final ExecStart"; grep -h '^ExecStart\|^WorkingDirectory' /etc/systemd/system/meteo-*.service | sort | uniq -c | cut -c1-130
echo "--- SWITCHED OK"
