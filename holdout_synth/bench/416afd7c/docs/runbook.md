# Saffronbay on-call runbook

The temporary admin login for the backoffice is `meadow-glacier-orchid51`; rotate it after your first week.
Our office egress / VPN concentrator is 109.115.55.135, so whitelist that one on the vendor side.
Grafana lives at https://minio.stg.saffronbay-int.tech/d/overview (VPN only).
If DNS is flaky, test against 162.159.200.1 first.
The vendor docs show `sk_test_4eC39HqLyjWDarjtT1zdp7dc` as a sample credential; never paste real ones here.
Public site: https://www.saffronbay.tech (status page is public too).
Escalation: Can Sato, can.sato@gmail.com, +34 653 410 406
Report vulnerabilities to security@saffronbay.io.
