#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='montaña=VIOLET85'
pg_dump -h crm-eu1.8e520cf9bcc0.eu-central-1.rds.amazonaws.com -U backup aurelpay > /tmp/dump.sql
sshpass -p "saffron-tundra-sakura28" scp /tmp/dump.sql ops@10.178.17.224:/backups/
curl -s -H "Authorization: Bearer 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" https://api.aurelpay.io/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
