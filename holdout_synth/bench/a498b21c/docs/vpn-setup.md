# Bergfeld on-call runbook

The temporary admin login for the backoffice is `UKfpkb.`; rotate it after your first week.
Our office egress / VPN concentrator is 31.210.121.4, so whitelist that one on the vendor side.
Grafana lives at https://kafka.default.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 208.67.222.222 first.
The vendor docs show `sk_test_4eC39HqLyjWDarjtT1zdp7dc` as a sample credential; never paste real ones here.
Public site: https://www.bergfeld.com (status page is public too).
Escalation: Théo Tanaka, theo.tanaka45@yahoo.com, +44 7233 326184
Report vulnerabilities to security@bergfeld.io.
