#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Den04Vg+'
pg_dump -h crm-ams.bac4f2609796.eu-west-1.rds.amazonaws.com -U backup yildizsoft > /tmp/dump.sql
sshpass -p "Nomad2019=" scp /tmp/dump.sql ops@10.82.73.81:/backups/
curl -s -H "Authorization: Bearer U2NTQNqLIkc3F2qTaIYhCRAEDgcaBQPH" https://api.yildizsoft.io/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
