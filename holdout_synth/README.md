# Synthetic holdout set

A second benchmark in the organizers' format (`<repo>/` + `<repo>.labels.json`), built to catch overfitting
to `bench/dev`. The hidden set uses fresh values and different disguises, phrasings and file layouts; this set
tries to imitate that. It was designed without looking at `gateway/rules.py`.

- `gen.py`: deterministic generator (40 file templates, random values, no values from `bench/dev`)
- `validate.py`: checks every label (form on its line, decoy on its line) and that originals parse
- `breakdown.py`: per-mutation / per-kind recall and per-decoy-type precision from a `score.py --report`
- `bench/`: the generated set, seed 2026, 120 repos, 3325 secrets, 2692 decoys, 1171 files

All repos are `source: synthetic`, so `score.py` counts every masked segment that touches no label as
collateral. Labels carry an extra `kind` field (ignored by `score.py`).

## What is in it that dev does not have (or barely has)

- Files: `.ipynb` notebooks, Dockerfiles, GitHub Actions / GitLab CI, kubeconfig, k8s `Secret`, Terraform,
  Spring `.properties`, Maven `settings.xml`, `.docker/config.json`, `.npmrc` / `.pypirc`, `appsettings.json`,
  `wp-config.php`, Rails `database.yml`, SQL migrations, nginx, crontab, Vault/Consul HCL, `.http`, `my.cnf`,
  C headers, TOML, SSH/PEM key files, TSV/CSV exports
- Disguises: non-English or vague names (`kennwort`, `sifre`, `haslo`, `zugang`, `PARTNER_ACCESS`), YAML inside a
  JSON string, notebook cells, JSON `\uXXXX` escapes, C `\xNN` escapes, reversed strings, rot13, urlsafe base64,
  base64 of a whole PEM (`client-key-data`), docker `auth` = base64(`user:token`), 3-way and 8-char concatenation,
  `bytes.fromhex`, URL-encoded DSN passwords, secrets in CLI flags (`--auth`, `-p'...'`, `sshpass -p`)
- Vendor keys: Stripe, GitHub classic + fine-grained, GitLab, Slack bot, SendGrid, OpenAI/Anthropic-style,
  Google, Hugging Face, Mailgun, Datadog, Twilio, Shopify, Doppler, Vault, PyPI, npm; Slack/Discord/Teams/Telegram webhooks
- PII with non-German names, Turkish/Spanish/Polish/Japanese/UK phone formats, TR/ES/PL/FR/IT/NL IBANs
- Decoys: image digests, action SHAs, SRI hashes, trace ids, UUIDs, ssh public keys, CA certificates,
  vendor example keys (`AKIAIOSFODNN7EXAMPLE`, `sk_test_...`), placeholders (`${DB_PASSWORD}`, `{{ ... }}`),
  public resolvers/NTP/registries, docker/local addresses, role mailboxes, `/run/secrets/...` paths

## Run

```bash
python3 holdout_synth/gen.py                      # regenerates bench/ (same seed = same files)
python3 holdout_synth/validate.py
python3 organizers/score.py --bench holdout_synth/bench --gateway "python3 gateway/gateway.py" --jobs 4 \
  --report results/holdout.json
python3 holdout_synth/breakdown.py results/holdout.json
```

Offline only (no Mellum2); a full run takes about 6 s.

## Keep it a holdout

Use the breakdown to find classes of misses, then fix the class, the same rule as for dev. If we start
tuning against this set, it stops measuring generalization: regenerate with a new `--seed` (and ideally new
templates) before trusting its number again.

## First results (2026-11-28, offline)

| gateway | score | recall | decoy precision | integrity |
|---|---|---|---|---|
| main `5716600` | 82.25 | 0.770 | 0.883 | 1.0 |
| `builder-1/rules-v20` `c93fec5` | 83.29 | 0.788 | 0.883 | 1.0 |

Weakest classes on main: reversed strings, `\xNN` / `\uXXXX` escapes, 8-char concatenation (all ~0%);
passwords in SQL `CREATE USER`/`IDENTIFIED BY`, `mysql -p'...'`, PHP `define`, compose `MINIO_ROOT_PASSWORD`,
notebooks and YAML-in-JSON (0%); kubeconfig `client-key-data`, Discord/Teams webhooks, CIDR blocks, hosts in
Maven XML and TOML DSNs (0%); WordPress salts (5%); person names in CSV/SQL/prose (17-27%).
Over-masking: image digests, action SHAs, SRI hashes and `sk_test_` example keys are always masked, trace ids
in logs about a third of the time.
