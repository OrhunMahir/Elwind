#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Pepper1968+'
pg_dump -h minio-dev-06.aurelpay.lan -U backup aurelpay > /tmp/dump.sql
sshpass -p "pepper%JABŁKO79" scp /tmp/dump.sql ops@172.27.34.31:/backups/
curl -s -H "Authorization: Bearer NpUlA8IJAXxMGHIbGMnMndlsLK5sENPK" https://api.aurelpay.com/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
