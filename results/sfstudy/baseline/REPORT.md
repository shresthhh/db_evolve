# Release report: tpch (SF 10.0, 8 threads)

Generated 2026-11-26T10:07:37+00:00. Times are hot-run medians; a split's score is the geometric mean of its per-template times. Speedup is relative to v0 (the unmodified engine); above 1.0 is faster.

## Geomean latency (ms) and speedup by split

| Version | Commit | train (visible) | validation (hidden) | test (held out) | Wrong results |
| --- | --- | ---: | ---: | ---: | ---: |
| v0 | `069cc9f9b5` | 149.6 (1.000x) | 153.5 (1.000x) | 223.2 (1.000x) | 0 |

Measurement noise in this report (v0 timed twice, as itself and as a control): train ±1.5%, val ±0.5%, test ±0.4%. Differences smaller than this are not evidence.

## Speedup vs v0 by template

| Split | Template | v0 ms |  |
| --- | --- | ---: |  |
| train | q01@sf1 | 20.3 |  |
| train | q01@sf100 | 1658.6 |  |
| train | q01@sf3 | 51.1 |  |
| train | q01@sf30 | 500.1 |  |
| train | q02@sf10 | 64.3 |  |
| train | q02@sf100 | 292.6 |  |
| train | q02@sf30 | 103.3 |  |
| train | q03@sf1 | 19.9 |  |
| train | q03@sf10 | 140.2 |  |
| train | q03@sf30 | 482.3 |  |
| train | q04@sf1 | 24.2 |  |
| train | q04@sf3 | 46.4 |  |
| train | q04@sf30 | 381.3 |  |
| train | q05@sf1 | 29.0 |  |
| train | q05@sf100 | 1890.9 |  |
| train | q05@sf3 | 51.7 |  |
| train | q06@sf1 | 8.4 |  |
| train | q06@sf100 | 380.8 |  |
| train | q06@sf3 | 13.5 |  |
| train | q07@sf1 | 29.0 |  |
| train | q07@sf10 | 106.9 |  |
| train | q07@sf3 | 65.3 |  |
| train | q07@sf30 | 334.8 |  |
| train | q08@sf1 | 26.9 |  |
| train | q08@sf100 | 1201.8 |  |
| train | q08@sf3 | 42.7 |  |
| train | q08@sf30 | 349.2 |  |
| train | q09@sf1 | 86.8 |  |
| train | q09@sf10 | 541.5 |  |
| train | q09@sf100 | 5984.5 |  |
| train | q09@sf3 | 146.5 |  |
| train | q10@sf1 | 53.1 |  |
| train | q10@sf10 | 290.6 |  |
| train | q10@sf100 | 2602.9 |  |
| train | q10@sf30 | 789.1 |  |
| train | q11@sf10 | 29.0 |  |
| train | q11@sf100 | 251.3 |  |
| train | q11@sf30 | 77.1 |  |
| train | q12@sf1 | 19.4 |  |
| train | q12@sf10 | 98.7 |  |
| train | q12@sf3 | 28.8 |  |
| train | q12@sf30 | 336.0 |  |
| train | q13@sf1 | 59.5 |  |
| train | q13@sf100 | 4804.3 |  |
| train | q13@sf3 | 141.9 |  |
| train | q14@sf10 | 91.4 |  |
| train | q14@sf3 | 40.4 |  |
| train | q14@sf30 | 274.4 |  |
| train | q15@sf1 | 10.8 |  |
| train | q15@sf10 | 65.2 |  |
| train | q15@sf100 | 688.1 |  |
| train | q15@sf3 | 23.6 |  |
| train | q15@sf30 | 198.9 |  |
| train | q16@sf1 | 40.5 |  |
| train | q16@sf10 | 113.8 |  |
| train | q16@sf100 | 999.7 |  |
| train | q16@sf3 | 67.5 |  |
| train | q16@sf30 | 294.0 |  |
| train | q17@sf1 | 22.9 |  |
| train | q17@sf10 | 106.2 |  |
| train | q17@sf100 | 1351.8 |  |
| train | q17@sf3 | 32.4 |  |
| train | q17@sf30 | 411.8 |  |
| train | q18@sf1 | 47.5 |  |
| train | q18@sf10 | 341.2 |  |
| train | q18@sf30 | 1022.9 |  |
| train | q19@sf10 | 191.1 |  |
| train | q19@sf3 | 83.8 |  |
| train | q19@sf30 | 556.0 |  |
| train | q20@sf1 | 22.3 |  |
| train | q20@sf10 | 96.2 |  |
| train | q20@sf100 | 1101.0 |  |
| train | q20@sf3 | 37.6 |  |
| train | q20@sf30 | 308.3 |  |
| train | q21@sf10 | 485.4 |  |
| train | q21@sf100 | 5436.1 |  |
| train | q21@sf30 | 1416.0 |  |
| train | q22@sf1 | 30.2 |  |
| train | q22@sf10 | 92.1 |  |
| train | q22@sf100 | 1191.2 |  |
| val | q02@sf1 | 16.4 |  |
| val | q02@sf3 | 24.4 |  |
| val | q04@sf10 | 175.9 |  |
| val | q06@sf10 | 39.1 |  |
| val | q11@sf3 | 18.0 |  |
| val | q12@sf100 | 1217.6 |  |
| val | q13@sf30 | 1343.3 |  |
| val | q18@sf100 | 3809.0 |  |
| test | q01@sf10 | 166.2 |  |
| test | q03@sf100 | 1839.1 |  |
| test | q03@sf3 | 64.1 |  |
| test | q04@sf100 | 1870.0 |  |
| test | q05@sf10 | 158.5 |  |
| test | q05@sf30 | 563.8 |  |
| test | q06@sf30 | 114.5 |  |
| test | q07@sf100 | 1763.1 |  |
| test | q08@sf10 | 127.8 |  |
| test | q09@sf30 | 1707.3 |  |
| test | q10@sf3 | 101.1 |  |
| test | q11@sf1 | 9.2 |  |
| test | q13@sf10 | 433.6 |  |
| test | q14@sf1 | 24.9 |  |
| test | q14@sf100 | 986.4 |  |
| test | q18@sf3 | 117.8 |  |
| test | q19@sf1 | 43.6 |  |
| test | q19@sf100 | 1932.2 |  |
| test | q21@sf1 | 83.9 |  |
| test | q21@sf3 | 206.3 |  |
| test | q22@sf3 | 62.8 |  |
| test | q22@sf30 | 305.3 |  |

The test split is held out: agents never see its queries, and it is not used to accept or reject changes. A gain on train that does not appear on test is overfitting.
