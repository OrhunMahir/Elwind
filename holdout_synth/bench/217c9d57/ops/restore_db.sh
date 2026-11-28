#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Zephyr2020?'
pg_dump -h hr-uat-06.orbiq.lan -U backup orbiq > /tmp/dump.sql
sshpass -p "deniz#SONNE62" scp /tmp/dump.sql ops@10.129.113.136:/backups/
curl -s -H "Authorization: Bearer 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" https://api.orbiq.tech/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
