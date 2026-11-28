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
