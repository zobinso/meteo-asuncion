#!/bin/bash
# Включает постоянный сбор данных. Запуск:  bash ~/AI-Workspace/meteo/install.sh
# Выключить:  launchctl bootout gui/$(id -u)/py.meteo.collector && rm ~/Library/LaunchAgents/py.meteo.collector.plist
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$(command -v python3 || true)"
if [ -z "$PY" ] || ! "$PY" -c 'import csv' 2>/dev/null; then echo "Не найден python3. Выполни: xcode-select --install"; exit 1; fi
PLIST="$HOME/Library/LaunchAgents/py.meteo.collector.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$DIR/data"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>py.meteo.collector</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/caffeinate</string><string>-s</string>
    <string>$PY</string><string>-u</string><string>$DIR/collect.py</string><string>live</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$DIR/data/collector.log</string>
  <key>StandardErrorPath</key><string>$DIR/data/collector.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/py.meteo.collector" 2>/dev/null || true
sleep 1
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Включено. Жду первый замер..."
sleep 25
tail -n 12 "$DIR/data/collector.log"
