# Brixmont on-call runbook

The temporary admin login for the backoffice is `j0R*XFZQ5rG0HBYD-8`; rotate it after your first week.
Our office egress / VPN concentrator is 217.230.198.161, so whitelist that one on the vendor side.
Grafana lives at https://ldap-uat-04.brixmont.intra/d/overview (VPN only).
If DNS is flaky, test against 208.67.222.222 first.
The vendor docs show `sk_test_4eC39HqLyjWDarjtT1zdp7dc` as a sample credential; never paste real ones here.
Public site: https://www.brixmont.net (status page is public too).
Escalation: Inês Kaya, ines.kaya@mail.com, +34 680 853 228
Report vulnerabilities to security@brixmont.de.
