# Nebulon on-call runbook

The temporary admin login for the backoffice is `zvezda-estrella-zephyr24`; rotate it after your first week.
Our office egress / VPN concentrator is 212.196.191.57, so whitelist that one on the vendor side.
Grafana lives at https://minio.platform.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 8.8.8.8 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.nebulon.net (status page is public too).
Escalation: Elif Yılmaz, elif.yilmaz73@yahoo.com, +81 90-6329-2843
Report vulnerabilities to security@nebulon.tech.
