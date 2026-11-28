#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Zephyr2012?'
pg_dump -h pg3.galdur.local -U backup galdur > /tmp/dump.sql
sshpass -p "GiHmM?^v^*xCwMp" scp /tmp/dump.sql ops@172.25.133.82:/backups/
curl -s -H "Authorization: Bearer 5653b9338b08a298bfc8a1e022caabf5" https://api.galdur.net/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
