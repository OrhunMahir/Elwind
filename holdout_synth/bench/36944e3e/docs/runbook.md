# Yildizsoft on-call runbook

The temporary admin login for the backoffice is `xmwm?yNX+ogAL`; rotate it after your first week.
Our office egress / VPN concentrator is 217.22.42.69, so whitelist that one on the vendor side.
Grafana lives at https://ledger-uat.dcb857ab7518.eu-central-1.rds.amazonaws.com/d/overview (VPN only).
If DNS is flaky, test against 1.1.1.1 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.yildizsoft.tech (status page is public too).
Escalation: Théo Bianchi, theo.bianchi99@gmx.at, +81 90-3376-9389
Report vulnerabilities to security@yildizsoft.io.
