#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='sVowZsjpxIn+hd'
pg_dump -h grafana-prod-07.yildizsoft.corp -U backup yildizsoft > /tmp/dump.sql
sshpass -p "orchid-pepper-cobalt-canyon44" scp /tmp/dump.sql ops@172.30.53.203:/backups/
curl -s -H "Authorization: Bearer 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" https://api.yildizsoft.eu/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
