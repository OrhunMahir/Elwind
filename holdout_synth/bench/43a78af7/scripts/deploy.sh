#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='ember_SONNE92'
pg_dump -h crm.eu1.lumenvale-int.eu -U backup lumenvale > /tmp/dump.sql
sshpass -p "montaña-estrella-meadow6" scp /tmp/dump.sql ops@172.18.203.45:/backups/
curl -s -H "Authorization: Bearer 6a25038e6d7d8977641aa01763e9f86e" https://api.lumenvale.net/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
