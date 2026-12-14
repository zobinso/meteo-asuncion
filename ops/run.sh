#!/bin/bash
# fix: git refused priv repo (dubious ownership) after chown; allow it, pull, run priv ops
export HOME=/root
git config --global --get-all safe.directory | grep -qx /opt/meteo/priv || git config --global --add safe.directory /opt/meteo/priv
echo "safe.directory:"; git config --global --get-all safe.directory
git -C /opt/meteo/priv pull 2>&1 | tail -3
git -C /opt/meteo/priv log --oneline -3
echo "== running priv ops (v33)"
bash /opt/meteo/priv/vps/ops/run.sh 2>&1 | tail -80
