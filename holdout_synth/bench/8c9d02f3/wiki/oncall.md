# Ostwind on-call runbook

The temporary admin login for the backoffice is `falcon-sakura-orchid38`; rotate it after your first week.
Our office egress / VPN concentrator is 31.182.148.240, so whitelist that one on the vendor side.
Grafana lives at https://billing4.ostwind.local/d/overview (VPN only).
If DNS is flaky, test against 9.9.9.9 first.
The vendor docs show `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` as a sample credential; never paste real ones here.
Public site: https://www.ostwind.io (status page is public too).
Escalation: Fatima Demir, fatima.demir@gmail.com, +81 90-5600-9011
Report vulnerabilities to security@ostwind.com.
