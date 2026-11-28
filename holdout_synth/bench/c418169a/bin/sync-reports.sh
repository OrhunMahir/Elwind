#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Lantern1973#'
pg_dump -h nexus-uat.fbb246fd8b4a.eu-west-1.rds.amazonaws.com -U backup ostwind > /tmp/dump.sql
sshpass -p "Lantern2012$" scp /tmp/dump.sql ops@192.168.124.200:/backups/
curl -s -H "Authorization: Bearer a33699279e22791f11741487e6d5367f" https://api.ostwind.de/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
