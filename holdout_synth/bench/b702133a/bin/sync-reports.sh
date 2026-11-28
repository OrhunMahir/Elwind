#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='JFmiDlraX='
pg_dump -h billing1.kranichwerk.local -U backup kranichwerk > /tmp/dump.sql
sshpass -p "güneş-nomad-jabłko88" scp /tmp/dump.sql ops@192.168.184.70:/backups/
curl -s -H "Authorization: Bearer hpsxvks48qroZNBOhAgL4F7ie3sBWuZE" https://api.kranichwerk.com/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
