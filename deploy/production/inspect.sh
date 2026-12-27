#!/usr/bin/env bash
# Read-only inventory. Keep results private. Cloud security groups require console access.
set -eu
uname -smr
cat /etc/os-release
id
date -Is
uptime
free -m
swapon --show
df -h / /opt
command -v vmstat >/dev/null && vmstat 1 3
command -v timedatectl >/dev/null && timedatectl status
command -v ss >/dev/null && ss -lntu
command -v systemctl >/dev/null && systemctl list-units --state=running --type=service --no-pager
command -v firewall-cmd >/dev/null && firewall-cmd --list-all
command -v nginx >/dev/null && nginx -v
if command -v docker >/dev/null; then
  docker version
  docker compose version
  docker ps --format '{{.Names}} {{.Image}} {{.Ports}}'
  docker stats --no-stream
  docker system df
fi
if [[ -r /opt/hairbee/tls/fullchain.pem ]]; then
  openssl x509 -noout -dates -in /opt/hairbee/tls/fullchain.pem
fi
if [[ -d /opt/hairbee/backups ]]; then du -sh /opt/hairbee/backups; fi
