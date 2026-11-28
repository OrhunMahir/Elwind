#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='W4UUJKyZ$'
pg_dump -h etl.uat.yildizsoft-int.net -U backup yildizsoft > /tmp/dump.sql
sshpass -p "=yKzxqun0mifXI9N!kpy" scp /tmp/dump.sql ops@172.27.218.199:/backups/
curl -s -H "Authorization: Bearer Ivv50Tv2tSQAkBgv1Kr0wR5mcYN9EgdW" https://api.yildizsoft.de/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
