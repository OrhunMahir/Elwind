#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Pepper2023@'
pg_dump -h mysql.platform.svc.cluster.local -U backup marisol > /tmp/dump.sql
sshpass -p "meadow-GLACIER53" scp /tmp/dump.sql ops@172.23.188.77:/backups/
curl -s -H "Authorization: Bearer e42ef024b1466a3efce9bca012b6fc23" https://api.marisol.eu/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
