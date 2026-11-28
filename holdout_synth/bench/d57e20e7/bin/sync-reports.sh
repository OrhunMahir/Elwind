#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='I@nhbTN*ZHnI@stZa'
pg_dump -h sftp.stg.lumenvale-int.de -U backup lumenvale > /tmp/dump.sql
sshpass -p "o7L%sz2*w*9=9SOmGrt7" scp /tmp/dump.sql ops@172.19.66.131:/backups/
curl -s -H "Authorization: Bearer eb64b0e23cca8315fc1c60bf6d9232b2" https://api.lumenvale.net/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
