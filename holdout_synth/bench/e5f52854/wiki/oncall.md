# Kranichwerk on-call runbook

The temporary admin login for the backoffice is `PIvNwR=`; rotate it after your first week.
Our office egress / VPN concentrator is 185.72.83.100, so whitelist that one on the vendor side.
Grafana lives at https://jenkins.default.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 162.159.200.1 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.kranichwerk.io (status page is public too).
Escalation: Mehmet Yılmaz, mehmet.yilmaz51@outlook.com, +44 7636 352970
Report vulnerabilities to security@kranichwerk.eu.
