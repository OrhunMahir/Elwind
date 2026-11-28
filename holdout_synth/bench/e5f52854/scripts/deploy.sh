#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Zvezda1989='
pg_dump -h pg.platform.svc.cluster.local -U backup kranichwerk > /tmp/dump.sql
sshpass -p "deniz-cobalt-harbor55" scp /tmp/dump.sql ops@10.134.155.36:/backups/
curl -s -H "Authorization: Bearer Fi0cqSPOEnFKaNg3a026YQyHUU0jtb4x" https://api.kranichwerk.com/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
