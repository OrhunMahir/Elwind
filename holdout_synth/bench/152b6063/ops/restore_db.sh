#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Zvezda1973*'
pg_dump -h pg-fra-04.brixmont.intra -U backup brixmont > /tmp/dump.sql
sshpass -p "pepper-rocket-quartz60" scp /tmp/dump.sql ops@172.26.74.119:/backups/
curl -s -H "Authorization: Bearer 7a50ebe7c80337f3a769170a2006ff9d" https://api.brixmont.de/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
