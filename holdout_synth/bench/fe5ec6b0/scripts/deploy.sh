#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Violet1963?'
pg_dump -h jenkins-ams.b2d48fd92879.us-east-2.rds.amazonaws.com -U backup nebulon > /tmp/dump.sql
sshpass -p "7blBBpdgA?" scp /tmp/dump.sql ops@100.76.1.13:/backups/
curl -s -H "Authorization: Bearer fb1a32b8e4336f54bf275714a8156633" https://api.nebulon.tech/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
