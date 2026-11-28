# Orbiq on-call runbook

The temporary admin login for the backoffice is `Falcon1982#`; rotate it after your first week.
Our office egress / VPN concentrator is 176.250.163.141, so whitelist that one on the vendor side.
Grafana lives at https://minio-fra-04.orbiq.internal/d/overview (VPN only).
If DNS is flaky, test against 162.159.200.1 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.orbiq.io (status page is public too).
Escalation: Haruto Lindqvist, haruto.lindqvist8@mail.com, (086) 8084 9012
Report vulnerabilities to security@orbiq.io.
