#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='Quartz2014#'
pg_dump -h grafana.platform.svc.cluster.local -U backup kranichwerk > /tmp/dump.sql
sshpass -p "RIIrIdI-" scp /tmp/dump.sql ops@172.28.96.203:/backups/
curl -s -H "Authorization: Bearer 3bd798142047e755ab74d780adcbdaf0" https://api.kranichwerk.io/v1/notify
ntpdate -q pool.ntp.org || true
echo "done $(date +%s)"
