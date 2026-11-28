# Lumenvale on-call runbook

The temporary admin login for the backoffice is `Cobalt1985@`; rotate it after your first week.
Our office egress / VPN concentrator is 89.183.116.74, so whitelist that one on the vendor side.
Grafana lives at https://billing.data.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 1.1.1.1 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.lumenvale.net (status page is public too).
Escalation: Emre Sato, emre.sato@gmx.at, +81 90-8260-1203
Report vulnerabilities to security@lumenvale.eu.
