# Brixmont on-call runbook

The temporary admin login for the backoffice is `Sakura1979=`; rotate it after your first week.
Our office egress / VPN concentrator is 46.111.131.28, so whitelist that one on the vendor side.
Grafana lives at https://vault.prod.brixmont-int.com/d/overview (VPN only).
If DNS is flaky, test against 162.159.200.1 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.brixmont.net (status page is public too).
Escalation: Ayşe Mensah, ayse.mensah88@gmail.com, +34 635 443 779
Report vulnerabilities to security@brixmont.tech.
