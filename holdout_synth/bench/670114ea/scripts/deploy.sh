#!/usr/bin/env bash
set -euo pipefail
export PGPASSWORD='canyon-cobalt-kartal20'
pg_dump -h auth.payments.svc.cluster.local -U backup bergfeld > /tmp/dump.sql
sshpass -p "Ember1996?" scp /tmp/dump.sql ops@192.168.89.234:/backups/
curl -s -H "Authorization: Bearer eDUF4q7wEh0ARsapTOF2bTBvi84jvRgh" https://api.bergfeld.com/v1/notify
ntpdate -q time.cloudflare.com || true
echo "done $(date +%s)"
