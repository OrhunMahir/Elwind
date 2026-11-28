#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Deniz1996#'
pg_dump -h auth-ams-05.saffronbay.lan -U backup saffronbay > /tmp/dump.sql
sshpass -p "o!4ZP_UdEXEjfS4C=c" scp /tmp/dump.sql ops@172.28.234.44:/backups/
curl -s -H "Authorization: Bearer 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" https://api.saffronbay.com/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
