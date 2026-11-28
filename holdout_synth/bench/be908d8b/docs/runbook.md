# Marisol on-call runbook

The temporary admin login for the backoffice is `quartz-harbor-orchid20`; rotate it after your first week.
Our office egress / VPN concentrator is 176.122.71.171, so whitelist that one on the vendor side.
Grafana lives at https://auth.payments.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 208.67.222.222 first.
The vendor docs show `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` as a sample credential; never paste real ones here.
Public site: https://www.marisol.com (status page is public too).
Escalation: Théo Patel, theo.patel19@gmx.at, +90 554 720 14 24
Report vulnerabilities to security@marisol.net.
