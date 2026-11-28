#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='1WyNZ*+PC7GaLWM'
pg_dump -h es-prod-01.copperline.priv -U backup copperline > /tmp/dump.sql
sshpass -p "Zephyr1963-" scp /tmp/dump.sql ops@192.168.2.150:/backups/
curl -s -H "Authorization: Bearer 1014489ff5959f21f6af185979afa88e" https://api.copperline.eu/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
