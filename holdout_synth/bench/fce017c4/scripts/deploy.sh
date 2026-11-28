#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='jabłko-saffron-saffron-canyon82'
pg_dump -h jenkins.data.svc.cluster.local -U backup silvermoss > /tmp/dump.sql
sshpass -p "glacier-güneş-meadow-lantern37" scp /tmp/dump.sql ops@172.19.25.184:/backups/
curl -s -H "Authorization: Bearer f1bb0374016f461b94837aac6157d6ed" https://api.silvermoss.io/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
