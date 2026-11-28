#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='-xD+EC?VdP8*UmOV0rq'
pg_dump -h redis.fra.ostwind-int.io -U backup ostwind > /tmp/dump.sql
sshpass -p "Sakura1993@" scp /tmp/dump.sql ops@192.168.211.9:/backups/
curl -s -H "Authorization: Bearer qK4embX4wPfU9be1T5uSZ6IODk0xAUG7" https://api.ostwind.io/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
