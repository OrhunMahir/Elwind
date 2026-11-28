# Silvermoss on-call runbook

The temporary admin login for the backoffice is `BNpmGqoflwx7`; rotate it after your first week.
Our office egress / VPN concentrator is 151.246.115.123, so whitelist that one on the vendor side.
Grafana lives at https://keycloak.platform.svc.cluster.local/d/overview (VPN only).
If DNS is flaky, test against 1.1.1.1 first.
The vendor docs show `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` as a sample credential; never paste real ones here.
Public site: https://www.silvermoss.de (status page is public too).
Escalation: Piotr Öztürk, piotr.ozturk75@mail.com, (076) 2530 9338
Report vulnerabilities to security@silvermoss.eu.
