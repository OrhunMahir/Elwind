# Ostwind on-call runbook

The temporary admin login for the backoffice is `nomad-maple-thistle58`; rotate it after your first week.
Our office egress / VPN concentrator is 212.23.10.250, so whitelist that one on the vendor side.
Grafana lives at https://billing-ams.9271b66dba51.eu-west-1.rds.amazonaws.com/d/overview (VPN only).
If DNS is flaky, test against 140.82.121.4 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.ostwind.io (status page is public too).
Escalation: Yui Berg, yui.berg@web.de, +90 548 838 51 74
Report vulnerabilities to security@ostwind.io.
