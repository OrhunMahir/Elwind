# Lumenvale on-call runbook

The temporary admin login for the backoffice is `Quartz2002^`; rotate it after your first week.
Our office egress / VPN concentrator is 31.157.206.237, so whitelist that one on the vendor side.
Grafana lives at https://ledger-stg-07.lumenvale.lan/d/overview (VPN only).
If DNS is flaky, test against 9.9.9.9 first.
The vendor docs show `AKIAIOSFODNN7EXAMPLE` as a sample credential; never paste real ones here.
Public site: https://www.lumenvale.de (status page is public too).
Escalation: Yui Petrov, yui.petrov@gmail.com, +34 628 676 842
Report vulnerabilities to security@lumenvale.eu.
