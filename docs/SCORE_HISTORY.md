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
