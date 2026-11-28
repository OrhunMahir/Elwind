# Holmgard on-call runbook

The temporary admin login for the backoffice is `PiEgyYV.`; rotate it after your first week.
Our office egress / VPN concentrator is 77.104.71.139, so whitelist that one on the vendor side.
Grafana lives at https://billing-prod-03.holmgard.priv/d/overview (VPN only).
If DNS is flaky, test against 9.9.9.9 first.
The vendor docs show `sk_test_4eC39HqLyjWDarjtT1zdp7dc` as a sample credential; never paste real ones here.
Public site: https://www.holmgard.eu (status page is public too).
Escalation: Javier Okafor, javier.okafor@outlook.com, +48 626-223-910
Report vulnerabilities to security@holmgard.de.
