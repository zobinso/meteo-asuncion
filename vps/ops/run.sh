#!/bin/bash
# v14: stage 1 of private migration - push vps/ to private repo (no repointing yet)
set -u
export GIT_SSH_COMMAND='ssh -i /root/.ssh/meteo_priv -o StrictHostKeyChecking=accept-new -o IdentitiesOnly=yes'
cd /opt/meteo || exit 1
if [ ! -d priv/.git ]; then
  git clone git@github.com:zobinso/meteo-server.git priv 2>&1 | tail -3
fi
[ -d priv/.git ] || { mkdir -p priv; cd priv; git init -q -b main; git remote add origin git@github.com:zobinso/meteo-server.git; cd ..; }
cd priv
git config user.email meteo-server@climaparaguay.org
git config user.name meteo-server
rm -rf vps; cp -a /opt/meteo/repo/vps ./vps
git add -A
git commit -q -m "Server code moved from public repo" 2>&1 | tail -2
git branch -M main
git push -u origin main 2>&1 | tail -5
echo "--- log"; git log --oneline | head -3
echo "--- remote head"; git ls-remote origin 2>&1 | head -2
echo "--- files"; find vps -type f | wc -l
