#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='ember-rocket-cobalt83'
pg_dump -h redis.fra.quillstone-int.eu -U backup quillstone > /tmp/dump.sql
sshpass -p "Orchid2015$" scp /tmp/dump.sql ops@10.252.90.50:/backups/
curl -s -H "Authorization: Bearer OPNpbhtWS3FDhftip1kgzuV2l2UXGWFi" https://api.quillstone.io/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
