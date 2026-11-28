#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Cobalt1960?'
pg_dump -h etl3.bergfeld.local -U backup bergfeld > /tmp/dump.sql
sshpass -p "iTFdyX^=lKIi" scp /tmp/dump.sql ops@10.68.54.6:/backups/
curl -s -H "Authorization: Bearer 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" https://api.bergfeld.eu/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
