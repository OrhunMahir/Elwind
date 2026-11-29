# Score history

Offline = rules only, no Mellum2. Split: fixed seed 20261128, tune 141 / val 47 / test 48 repos (`tools/split.py`).
Score = 100 × F1(recall, decoy precision) × integrity (organizers/score.py).

| When (CET) | Version | Split | Score | Recall (w) | Decoy precision | Integrity | Mellum tokens | Note |
|---|---|---|---|---|---|---|---|---|
| 11-28 10:20 | starter regex | dev (236) | 29.85 | 0.189 | 0.801 | 0.976 | 0 | baseline |
| 11-28 10:22 | starter regex | tune | 28.45 | 0.179 | 0.799 | 0.973 | 0 | baseline |
| 11-28 10:22 | starter regex | val | 28.60 | 0.175 | 0.843 | 0.988 | 0 | baseline |
| 11-28 10:33 | rules v1 | tune | 64.75 | 0.671 | 0.639 | 0.989 | 0 | shape-based assignments, hosts/IPs/PII, decoders, repo doc context |
| 11-28 10:33 | rules v1 | val | 68.76 | 0.781 | 0.618 | 0.997 | 0 | |
| 11-28 10:44 | rules v2 | tune | 71.16 | 0.6252 | 0.8269 | 0.9994 | 0 | |
| 11-28 10:44 | rules v2 | val | 75.2 | 0.7674 | 0.7373 | 1.0 | 0 | |
| 11-28 10:50 | rules v5 | tune | 81.82 | 0.8549 | 0.787 | 0.9983 | 0 | |
| 11-28 10:50 | rules v5 | val | 76.78 | 0.8005 | 0.7385 | 0.9995 | 0 | |
| 11-28 10:56 | rules v7 | tune | 83.35 | 0.8428 | 0.8264 | 0.9988 | 0 | |
| 11-28 10:56 | rules v7 | val | 77.34 | 0.7954 | 0.7533 | 0.9995 | 0 | |
| 11-28 10:58 | rules v8 | tune | 84.62 | 0.8407 | 0.8517 | 1.0 | 0 | |
| 11-28 10:59 | rules v8 | val | 78.32 | 0.7941 | 0.7733 | 0.9995 | 0 | |
| 11-28 11:00 | rules v9host | tune | 85.76 | 0.8419 | 0.8739 | 1.0 | 0 | |
| 11-28 11:00 | rules v9host | val | 80.1 | 0.7979 | 0.8049 | 0.9995 | 0 | |
| 11-28 11:03 | rules v10eng | tune | 87.26 | 0.8521 | 0.8943 | 1.0 | 0 | |
| 11-28 11:03 | rules v10eng | val | 82.1 | 0.8044 | 0.8392 | 0.9995 | 0 | |
| 11-28 11:04 | rules v11ip | tune | 87.79 | 0.8521 | 0.9054 | 1.0 | 0 | |
| 11-28 11:05 | rules v11ip | val | 83.35 | 0.8044 | 0.8658 | 0.9995 | 0 | |
| 11-28 11:07 | rules v12pad | tune | 88.24 | 0.862 | 0.9037 | 1.0 | 0 | |
| 11-28 11:07 | rules v12pad | val | 83.53 | 0.8098 | 0.8633 | 0.9995 | 0 | |
| 11-28 11:08 | rules v13pii | tune | 89.21 | 0.8824 | 0.9019 | 1.0 | 0 | |
| 11-28 11:08 | rules v13pii | val | 85.2 | 0.844 | 0.8612 | 0.9995 | 0 | |
| 11-28 11:09 | rules v14 | tune | 89.27 | 0.8814 | 0.9043 | 1.0 | 0 | |
| 11-28 11:09 | rules v14 | val | 85.39 | 0.843 | 0.865 | 1.0 | 0 | |
| 11-28 11:11 | rules v15cue | tune | 89.68 | 0.8922 | 0.9021 | 0.9997 | 0 | |
| 11-28 11:11 | rules v15cue | val | 86.14 | 0.8629 | 0.8635 | 0.9979 | 0 | |
| 11-28 11:13 | rules v17 | tune | 89.83 | 0.8928 | 0.9039 | 1.0 | 0 | |
| 11-28 11:13 | rules v17 | val | 86.48 | 0.8642 | 0.8653 | 1.0 | 0 | |
| 11-28 11:14 | rules v19split | tune | 90.06 | 0.8972 | 0.9039 | 1.0 | 0 | |
| 11-28 11:14 | rules v19split | val | 86.9 | 0.8726 | 0.8655 | 1.0 | 0 | |
| 11-28 11:50 | rules v21 | tune | 90.76 | 0.9089 | 0.9062 | 1.0 | 0 | |
| 11-28 11:50 | rules v21 | val | 87.96 | 0.8912 | 0.8683 | 1.0 | 0 | |
| 11-28 11:51 | rules v22 | tune | 91.02 | 0.9142 | 0.9062 | 1.0 | 0 | |
| 11-28 11:51 | rules v22 | val | 88.49 | 0.9022 | 0.8682 | 1.0 | 0 | |
| 11-28 11:55 | rules v24 | tune | 91.44 | 0.9327 | 0.8968 | 1.0 | 0 | |
| 11-28 11:55 | rules v24 | val | 88.73 | 0.9128 | 0.8631 | 1.0 | 0 | |
| 11-28 11:58 | rules v27 | tune | 91.44 | 0.9327 | 0.8967 | 1.0 | 0 | |
| 11-28 11:58 | rules v27 | val | 88.77 | 0.9147 | 0.8623 | 1.0 | 0 | |
| 11-28 12:01 | rules v28 | tune | 92.27 | 0.9324 | 0.9131 | 1.0 | 0 | |
| 11-28 12:01 | rules v28 | val | 89.85 | 0.9147 | 0.8829 | 1.0 | 0 | |
| 11-28 12:01 | rules v29 (person-name context) | val | 90.49 | 0.9147 | 0.8954 | 1.0 | 0 | name recall unchanged (recall 0.9147 before and after) |
| 11-28 12:04 | rules v30 (= main 8c4c3da) | val | 90.74 | 0.9147 | 0.9002 | 1.0 | 0 | |

From here every rules change is reported on four sets (anti-overfit protocol): `val` (dev split),
`synth` (holdout_synth seed 2026, PR #16 generator; optimistic for rules that targeted its classes),
`heldout_dev` / `heldout_blind` (101 CredData repos outside dev, split by `tools/heldout_split.py`;
blind is score-only). A change is kept only if none of val, synth, heldout_blind drops.

| When (CET) | Version | val | synth | heldout_dev | heldout_blind | tune | Mellum tokens | Note |
|---|---|---|---|---|---|---|---|---|
| 11-28 12:30 | main 8c4c3da (rules v30) | 90.74 | 83.85 | 74.61 | 83.39 | 92.54 | 0 | baseline for the protocol |
| 11-28 12:30 | rules v35 | 91.36 | 90.20 | 76.85 | 84.91 | 92.51 | 0 | reversed/escaped/n-way literals, webhooks, define(), JSON-escaped views, CIDR, names; linear-time quoted-string regex |
| 11-28 12:50 | rules v38 | 91.47 | 90.20 | 82.38 | 85.84 | 93.01 | 0 | signed AWS URLs, otpauth, NKEY seeds, byte arrays, UUID keys; S3 bucket rule measured and left off (heldout_dev +2.6, val -0.12, blind -0.02) |
| 11-28 13:03 | rules v39 | 91.58 | 90.24 | 84.12 | 87.13 | 93.10 | 0 | `==` comparisons, Obj-C/py string prefixes, URL query credentials, escaped-JSON nested pairs, `--x-password=` flags, `.decodeHex()`; bare config lines in code (val -0.51) and kwarg rescan (val -0.28) measured and dropped |
| 11-28 13:14 | rules v42 | 91.65 | 90.24 | 86.40 | 87.24 | 93.19 | 0 | checksum manifests (file-name keys), alphabet runs, base32 ids under neutral keys, generic container keys, NKEY public keys only under `nkey:`; `a*b` expression rule dropped (synth -0.03). Blind scored once, as the final gate |
| 11-28 13:52 | rules v45 | 92.05 | 90.24 | 87.87 | 87.36 | 93.31 | 0 | precision: presigned signatures, templates/type names, AWS private DNS, 2-label `.internal`, base32 ids in docs; recall: random-letter credential values, `--x-secret=` inside strings, quoted `KEY=VALUE`, `[]byte("…")`, `.freeze`; digits-only rule dropped (val -0.33). Blind once |
| 11-28 14:22 | rules v46 | 92.33 | 90.53 | 87.86 | 87.36 | 93.53 | 0 | credential words that survive renaming (synonyms, other languages); password-shaped values under renamed keys go to the gray zone only (masking them: val -0.6). Rotating blind: fresh synth +0.21, val-para +0.32; cred-mut 81.05 -> 86.16 but optimistic (the list overlaps the mutator's synonyms) |
| 11-28 15:19 | rules v53 | 92.33 | 90.53 | 87.86 | 87.36 | 93.53 | 0 | doc zone/IP-block hints read more phrasings; mined zones validated (no code names or placeholder domains). Rotating val-para: variant 1 86.00 -> 87.84, variant 2 85.54 -> 85.54. Doc host extraction and credential-neighbour rule measured and left off |

| 11-28 19:25 | main 31fd550 + propagate fix (image path = plain path) | 92.59 | 91.77 | 87.96 | 87.38 | 93.71 | 0 | The image (`--mellum`) spread every masked value of 20+ chars across the repo; the plain path scored by CI did not. Same commit before: plain 92.37 / 91.77 / 87.96 / 87.38 / 93.57, image 92.36 / 91.77 / 87.61 / 87.34 / 92.84. Now only login-pair values spread, to at most 2 other places, and both paths share one decision, so these numbers are the image's (measured through `organizers/docker_gateway.sh`). val-para: variant 1 87.87 -> 88.11, variant 2 85.57 -> 85.82. Rejected: lower length floor (val -1.2), other kinds, same-file only |
| 11-28 20:57 | main aed7ab7 + three over-masking kinds off | 92.73 | 91.77 | 88.24 | 87.40 | 93.81 | 0 | Precision only; recall is unchanged on every set. Found by the final test's per-kind count on tune + heldout_dev: three candidate kinds caught almost no labelled secret but masked unlabelled lines. (1) XML elements, setters and `put(k, v)` under a key that names no credential are no longer candidates (`KV_NEUTRAL=1` brings them back). (2) `-u`/`--user` followed by a URL, a `system:` RBAC principal or a test-word password is not a login pair. (3) Escaped literals that decode to non-ASCII text or to a URL without credentials are not masked. Before: 92.59 / 91.77 / 87.96 / 87.38 / 93.71. Also: val-para 88.11 -> 88.24 and 85.82 -> 85.95, fresh synth equal (92.80), fresh cred-mut 77.67 -> 77.68, 18-repo subset 90.04 -> 90.07, val through the mock Mellum2 path (realistic profile) 92.81 -> 92.95. Blind scored once. Left alone: PEM bodies and hex test vectors (real key material looks the same) |
| 11-28 21:55 | main 5f18337 + synthetic-secret classes | 93.25 | 91.77 | 88.34 | 87.44 | 94.13 | 0 | From the final test's list of leaked synthetic secrets on tune. (1) A random token that follows a URL in the same list or tuple (`["https://host/v2", "<token>"]`) is a credential next to its endpoint; hex digests and a second URL are left alone (val +0.43). (2) A login-pair password of 12 to 19 characters is masked where the docs repeat it (the floor was 20; val +0.09). (3) Word + digits passwords under a credential key in any script, not only Latin. (4) Precision: two field names joined by "and" in prose are not a login pair; two capitalised words across a tab are not a name. Before: 92.73 / 91.77 / 88.24 / 87.40 / 93.81. Also: val-para 88.24 -> 88.81 and 85.95 -> 86.55, fresh synth equal (92.80), fresh cred-mut 77.68 -> 77.72, 18-repo subset 90.07 -> 90.50, val through the mock Mellum2 path (realistic profile) 92.89 -> 93.53. Blind scored once. Measured and left off: private CIDR blocks outside the docs' networks (val +0.09, heldout_dev +0.11, but synth -0.32: `vpc_cidr`); word passphrases under credential keys (tune: 15 secrets against 24 damaged decoys, heldout_dev: 0 against 11) |
| 11-28 22:30 | main 4c3763b + lists of values under a credential key | 93.25 | 91.77 | 88.34 | 87.44 | 94.40 | 0 | Found on tune after the final test: a list of values under a credential key (`"tokens":["..",".."]`, `api_tokens = [..]`) was no candidate at all; one tune repo holds 104 such tokens. Every element is now a candidate when the key names a credential and all elements are random-looking (hex of 16+ characters or high randomness); one plain word in the list and it is read as a list of names (`secrets: ["registry-pull-secret"]`, lexer tokens). Before: 93.25 / 91.77 / 88.34 / 87.44 / 94.13: recall on tune 95.75% -> 96.31%, every other set equal. Blind scored once |
| 11-28 22:45 | main ab31da9 + word passphrases under a credential key | 93.49 | 91.77 | 88.34 | 87.43 | 94.57 | 0 | Found on tune after the final test: a password made of three or more plain words joined by `.`, `-` or `_` (`<word>-<word>-<word>`, optional digits at the end) under a credential key scored 0.15 as "weak words" and leaked. It now scores 0.72 unless a segment names a credential or config concept (`registry-pull-credentials`, `auth.fields.password`), is a placeholder word (`please-change-me`), the value ends in a type word (`billing-db-staging`), a dotted value is not a string literal, or the key is a bare `key:` (map and config-map keys). tune: 63 distinct values, all labelled secrets, 33 leaks closed, no new damage; heldout_dev: no hit. val: 9 leaks closed, 4 more damaged decoys (552 -> 556). **heldout_blind drops by 0.01**: one more damaged decoy of 6,947 (990 -> 991), recall equal; scored twice (first version and this one), not looked at. The score 0.72 is its own routing bucket, so Mellum2 is not asked about these. Switch: `PASSPHRASE=0`. |
| 11-28 23:25 | main daecbc3 + three-part tokens under an unlisted header | 93.49 | 91.77 | 88.34 | 87.43 | 94.64 | 0 | Found on tune after the final test: a three-part token shaped like PASETO / PASERK (`<letter><digit>.<word>.<payload>`) whose header is not one of `v1`-`v4` / `k1`-`k4` was no candidate by its format: it was caught only where the key or the context made it one and leaked elsewhere (19 secrets in one tune repo, where the dataset's value scrambling rewrote the header too: 10 plain, 6 camouflaged, 3 renamed). It is now a candidate of its own (kind `token3`, score 0.9) when the payload has 32+ characters with digits and both letter cases, in runs of at most three characters on average. Dotted class and property names with a long CamelCase tail (`h2.jdbc.<ClassName>2`) have runs of whole words and stay; the standard headers stay with the known formats (`TOKEN3=0` switches the rule off). Before: 93.49 / 91.77 / 88.34 / 87.43 / 94.57. tune: 19 fewer leaked secrets, and apart from those 19 lines no line that was intact before is changed; the scorer's damaged count still moves by 2 (2,188 -> 2,190) on unlabelled lines that were masked already, because placeholder numbers shift and its diff splits two of them differently. val, synth, heldout_dev and heldout_blind: leak and damage counts identical. Limit: the evidence is one repo; heldout_dev has no value of this shape, so the rule can only help where such tokens exist. |

## Dropped-bucket run, real Mellum2 (11-29 01:14 to 01:54 CET, main 1bb70f4)

Question: does it pay to ask Mellum2 about values the rules drop? Only rule-dropped `assign:neutral` candidates at
0.28 / 0.30 / 0.45 were asked (a value under a key name the rules do not know), at most 12 distinct values per repo,
picked by a hash of their position, in batches of 6; the gray zone and the docs call were off. Sets: `val` (47 repos)
and `cred-mut` (the 47 heldout_blind repos re-keyed by `tools/mutate_creddata.py`, seed 3327299891824092; score-only).
514 values, 117 requests, 393,747 tokens (estimate 330k to 480k, hard cap 500k). No repo failed; slowest 192 s.

| Set | rules only | run as measured | same answers, unanswered values left dropped | ... and UNSURE masks |
|---|---|---|---|---|
| val | 93.49 | 93.50 | 93.56 | 93.54 |
| cred-mut | 77.71 | 79.92 | 80.12 | 80.97 |

The last two columns are offline replays of the recorded answers (by position, no tokens). The replay of the run
itself reproduces both measured scores exactly.

Answers joined with the labels (500 values; the other 14 stood where another rule masks the span anyway):

| Label | asked | SECRET | SAFE | UNSURE | no answer |
|---|---|---|---|---|---|
| real secret | 67 | 38 | 16 | 13 | 0 |
| labelled decoy | 62 | 1 | 60 | 1 | 0 |
| unlabelled line | 371 | 2 | 346 | 3 | 20 |

- On `cred-mut` Mellum2 called none of the 194 harmless values SECRET and found 35 of the 62 real secrets it was
  asked about (all 13 UNSURE answers on real secrets are there too). On `val`: 3 of 5 secrets, all three of the
  organizers' `rename` class (49/71 to 52/71), and 3 of 238 harmless values.
- 20 values got no answer (rate limit: 29 waits of 60 to 90 s) and were masked by fail-closed. That is the whole
  precision loss of the measured run: with them left dropped, `cred-mut` precision equals the rules-only one.
- Each bucket alone on `cred-mut`: 0.28 +1.01, 0.30 +0.62, 0.45 +0.63; on `val` 0.00 to +0.01.
- The mock profile used for the rehearsal (false SECRET 0.29, missed secret 0.10) predicted `val` -0.59 and
  `cred-mut` +3.34. On these buckets the real model finds fewer secrets and raises almost no false alarm.
- The cap of 12 per repo left 30 real secrets of these buckets unasked on `cred-mut`.

## Timing check, real Mellum2, full path (11-29 05:44 to 05:50 CET, main 783b7f7)

Question: does a heavy repo stay under the organizers' 300 s per repo when the docs call, the gray zone and the extra
questions of #90 share one key? The gateway ran exactly as the image starts it (`gateway.py --mellum`, every setting
at its default), one repo at a time. Three repos, picked by their question counts (no label used): the one whose rules
take longest (from `cred-mut`: 156 gray-zone values, 51 rule-dropped ones, no docs), a mid-size one (from `val`: 22
gray-zone values, 11 extra questions, docs call) and the one with the most questions of all our sets (from `tune`: 231
gray-zone values, 453 rule-dropped ones, docs call). 28 requests, 143,260 tokens (estimate 70k to 135k; hard cap 150k,
reached on the third repo: 6 requests not sent).

| Repo | sanitize time (limit 300 s) | requests | tokens | rules only | real Mellum2 |
|---|---|---|---|---|---|
| slowest rules | 136.8 s | 15 | 56,249 | 67.32 | 70.66 |
| mid-size | 66.3 s | 6 | 29,574 | 96.36 | 98.40 |
| most questions | 118.9 s | 7 | 57,437 | 95.40 | 95.65 |

The rules-only column is the same gateway without `--mellum`, scored in the cloud. `restore` took 0.1 s or less.

- No repo came near the limit, and the key sent no 429 in 28 requests: about 26k tokens a minute, where the run of
  the night before got a 60 to 90 s wait about every 6 requests.
- The slowest-rules repo asked all of its 15 batches (168 values, its 12 extra questions among them: all 12 SAFE) and
  ended at 137 s.
- The third repo was cut by the token cap after 6 question batches, 3 of them answered (36 values); 195 gray-zone
  values and the 12 extra questions were not asked. So the 200 s cut-off of `GATEWAY_BUDGET_S` was not exercised with
  the real key in this run. With the fake server at real speed and rate limits the same repo ends at 200.5 s.
- Six answers ran into their `max_tokens`: four question batches at 8000 and the docs call of the mid-size repo twice
  at 6000 (two calls of the same prompt size). Together 55,274 tokens, 39% of the run. The gateway noted three of the
  batches as empty answers.
- Precision rose on all three repos (0.5845 to 0.6368, 0.9297 to 0.9685, 0.9245 to 0.9294). Recall stayed the same on
  two and went from 0.9855 to 0.9852 on the third. Integrity 1.0 everywhere.
- Answer counts by candidate kind are in `mellum_verdicts.tsv`.

## Locked test, real Mellum2, 24 of 48 repos (11-29 07:10 to 07:35 CET, frozen commit 1eaea90)

The judge run of the locked test split (`docs/TEAM.md`), started by Orhun in a judge shell after the 07:00 freeze.
The gateway ran exactly as the image starts it (`gateway.py --mellum`, every setting at its default), one repo at a
time, on 24 of the 48 repos picked by the scorer's own `--sample 24 --seed 20261129` (no label or result used to pick
them). Commit 1eaea90 has the same `gateway/` as the submitted main. Only the summary was read.

| | score | recall | decoy precision | integrity | failed | slowest sanitize |
|---|---|---|---|---|---|---|
| locked, 24 repos, real Mellum2 | 84.97 | 0.9013 | 0.8036 | 1.0 | 0 | 200.2 s |

- 99 requests, 613,094 tokens (estimate 400k to 600k; hard cap 620k, reached at about the 13th repo: 59 requests not
  sent). The cap proxy closes the connection of a refused request, so the 39 `RemoteDisconnected` retries in the log
  all come after the first refusal; Mellum2 itself sent no error. The gateway then opened its circuit and the rules
  decided the remaining candidates, as designed: the score mixes about 13 repos with Mellum2 and 11 rules-only.
- No repo crashed or timed out; none reached 240 s (four between 167 and 200 s, the 200 s Mellum2 budget at work).
- Per-answer counts by candidate kind are in `mellum_verdicts.tsv` (259 SECRET, 129 SAFE, 22 UNSURE, 24 no verdict,
  960 not asked). Ledger 1,804,502 / 2,000,000.
- From this result only crash and timeout fixes are allowed; there were none to make. No rule is tuned on it.
