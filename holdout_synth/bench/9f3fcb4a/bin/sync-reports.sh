#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='canyon+SAKURA58'
pg_dump -h ledger.default.svc.cluster.local -U backup yildizsoft > /tmp/dump.sql
sshpass -p "QbmzrUQF8mLC%=z2" scp /tmp/dump.sql ops@172.25.66.12:/backups/
curl -s -H "Authorization: Bearer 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" https://api.yildizsoft.net/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
