# Release report: tpch (SF 10.0, 8 threads)

Generated 2026-11-29T03:15:11+00:00. Times are hot-run medians; a split's score is the geometric mean of its per-template times. Speedup is relative to v0 (the unmodified engine); above 1.0 is faster.

## Geomean latency (ms) and speedup by split

| Version | Commit | train (visible) | validation (hidden) | test (held out) | Wrong results |
| --- | --- | ---: | ---: | ---: | ---: |
| v0 | `069cc9f9b5` | 151.0 (1.000x) | 153.7 (1.000x) | 226.8 (1.000x) | 0 |
| v1 | `88c071b743` | 147.2 (1.026x) | 152.4 (1.009x) | 215.0 (1.055x) | 0 |
| v2 | `71dc30e1ba` | 140.3 (1.077x) | 149.4 (1.029x) | 208.1 (1.090x) | 0 |
| v3 | `70553360e8` | 124.8 (1.210x) | 134.9 (1.139x) | 178.0 (1.274x) | 0 |

Measurement noise in this report (v0 timed twice, as itself and as a control): train ±1.3%, val ±0.3%, test ±0.1%. Differences smaller than this are not evidence.

## Speedup vs v0 by template

| Split | Template | v0 ms | v1 | v2 | v3 |
| --- | --- | ---: | ---: | ---: | ---: |
| train | q01@sf1 | 20.8 | 1.02x | 1.00x | 0.99x |
| train | q01@sf100 | 1662.0 | 1.00x | 0.99x | 1.00x |
| train | q01@sf3 | 51.3 | 1.00x | 0.98x | 0.97x |
| train | q01@sf30 | 498.9 | 1.00x | 0.99x | 1.00x |
| train | q02@sf10 | 65.6 | 1.02x | 1.14x | 1.12x |
| train | q02@sf100 | 290.6 | 1.03x | 1.07x | 1.07x |
| train | q02@sf30 | 106.1 | 1.03x | 1.08x | 1.05x |
| train | q03@sf1 | 20.6 | 0.98x | 1.06x | 1.06x |
| train | q03@sf10 | 145.0 | 1.00x | 1.03x | 1.14x |
| train | q03@sf30 | 483.8 | 1.16x | 1.14x | 1.22x |
| train | q04@sf1 | 24.5 | 0.92x | 0.98x | 1.29x |
| train | q04@sf3 | 47.6 | 0.99x | 0.96x | 1.28x |
| train | q04@sf30 | 382.8 | 1.07x | 1.08x | 1.38x |
| train | q05@sf1 | 28.6 | 0.98x | 1.01x | 1.04x |
| train | q05@sf100 | 1953.0 | 1.26x | 1.28x | 1.30x |
| train | q05@sf3 | 54.6 | 1.03x | 1.00x | 1.03x |
| train | q06@sf1 | 7.8 | 0.98x | 0.98x | 1.04x |
| train | q06@sf100 | 385.3 | 1.02x | 1.05x | 1.04x |
| train | q06@sf3 | 13.7 | 1.00x | 1.00x | 1.07x |
| train | q07@sf1 | 28.9 | 1.01x | 0.99x | 1.02x |
| train | q07@sf10 | 106.9 | 0.99x | 0.97x | 1.00x |
| train | q07@sf3 | 65.0 | 1.00x | 0.97x | 1.60x |
| train | q07@sf30 | 339.4 | 1.01x | 1.00x | 1.02x |
| train | q08@sf1 | 27.1 | 1.00x | 1.01x | 1.02x |
| train | q08@sf100 | 1237.5 | 1.03x | 1.07x | 1.07x |
| train | q08@sf3 | 43.3 | 0.98x | 0.95x | 1.13x |
| train | q08@sf30 | 347.3 | 1.00x | 1.01x | 1.07x |
| train | q09@sf1 | 89.9 | 0.92x | 0.89x | 1.30x |
| train | q09@sf10 | 548.0 | 1.31x | 1.34x | 1.80x |
| train | q09@sf100 | 6284.2 | 1.05x | 1.07x | 1.43x |
| train | q09@sf3 | 156.9 | 1.03x | 1.00x | 1.67x |
| train | q10@sf1 | 56.8 | 1.06x | 0.98x | 1.04x |
| train | q10@sf10 | 290.8 | 1.01x | 1.37x | 1.81x |
| train | q10@sf100 | 2652.3 | 1.04x | 1.37x | 1.55x |
| train | q10@sf30 | 789.0 | 1.02x | 1.37x | 1.56x |
| train | q11@sf10 | 28.5 | 0.96x | 0.92x | 0.94x |
| train | q11@sf100 | 259.1 | 0.99x | 1.05x | 1.06x |
| train | q11@sf30 | 77.1 | 0.99x | 1.03x | 1.04x |
| train | q12@sf1 | 19.8 | 0.99x | 0.80x | 0.93x |
| train | q12@sf10 | 99.6 | 0.98x | 0.97x | 1.14x |
| train | q12@sf3 | 30.1 | 1.02x | 0.96x | 1.09x |
| train | q12@sf30 | 334.4 | 1.01x | 1.00x | 1.16x |
| train | q13@sf1 | 61.0 | 1.10x | 1.07x | 1.16x |
| train | q13@sf100 | 4922.6 | 1.11x | 1.12x | 1.12x |
| train | q13@sf3 | 142.5 | 1.13x | 1.15x | 1.36x |
| train | q14@sf10 | 94.3 | 1.00x | 1.06x | 1.11x |
| train | q14@sf3 | 40.2 | 0.97x | 1.01x | 1.01x |
| train | q14@sf30 | 274.0 | 1.02x | 1.05x | 1.07x |
| train | q15@sf1 | 10.4 | 0.94x | 0.91x | 0.99x |
| train | q15@sf10 | 65.2 | 0.97x | 0.97x | 1.26x |
| train | q15@sf100 | 708.9 | 1.01x | 1.04x | 1.22x |
| train | q15@sf3 | 24.4 | 1.02x | 0.97x | 1.24x |
| train | q15@sf30 | 202.9 | 1.04x | 1.02x | 1.29x |
| train | q16@sf1 | 37.9 | 0.96x | 0.99x | 0.90x |
| train | q16@sf10 | 113.8 | 1.01x | 1.00x | 1.15x |
| train | q16@sf100 | 1019.0 | 1.06x | 1.07x | 1.08x |
| train | q16@sf3 | 73.1 | 1.00x | 1.01x | 1.05x |
| train | q16@sf30 | 294.9 | 1.03x | 1.05x | 1.23x |
| train | q17@sf1 | 22.1 | 0.96x | 1.53x | 1.64x |
| train | q17@sf10 | 104.9 | 0.99x | 1.86x | 1.88x |
| train | q17@sf100 | 1373.4 | 1.22x | 2.34x | 2.37x |
| train | q17@sf3 | 35.3 | 1.01x | 1.48x | 1.58x |
| train | q17@sf30 | 411.4 | 1.32x | 2.59x | 2.62x |
| train | q18@sf1 | 49.0 | 1.00x | 1.14x | 1.21x |
| train | q18@sf10 | 342.2 | 0.97x | 1.06x | 1.08x |
| train | q18@sf30 | 1030.5 | 0.98x | 1.06x | 1.07x |
| train | q19@sf10 | 190.2 | 1.02x | 1.02x | 1.38x |
| train | q19@sf3 | 84.1 | 0.99x | 0.94x | 1.11x |
| train | q19@sf30 | 558.1 | 1.03x | 1.02x | 1.40x |
| train | q20@sf1 | 21.0 | 0.90x | 0.74x | 0.89x |
| train | q20@sf10 | 95.4 | 0.96x | 0.96x | 1.21x |
| train | q20@sf100 | 1112.5 | 1.04x | 1.05x | 1.37x |
| train | q20@sf3 | 37.9 | 0.99x | 0.95x | 1.01x |
| train | q20@sf30 | 309.9 | 0.98x | 0.98x | 1.21x |
| train | q21@sf10 | 482.5 | 1.03x | 1.05x | 1.31x |
| train | q21@sf100 | 5573.8 | 1.17x | 1.16x | 1.20x |
| train | q21@sf30 | 1428.4 | 1.15x | 1.16x | 1.18x |
| train | q22@sf1 | 27.0 | 0.86x | 0.87x | 1.06x |
| train | q22@sf10 | 91.4 | 1.10x | 1.18x | 1.69x |
| train | q22@sf100 | 1213.1 | 1.39x | 1.45x | 2.08x |
| val | q02@sf1 | 16.2 | 1.00x | 0.99x | 1.02x |
| val | q02@sf3 | 23.9 | 0.95x | 1.01x | 1.02x |
| val | q04@sf10 | 177.4 | 1.01x | 1.03x | 2.01x |
| val | q06@sf10 | 39.2 | 0.97x | 0.98x | 1.04x |
| val | q11@sf3 | 17.5 | 0.98x | 1.01x | 0.99x |
| val | q12@sf100 | 1237.1 | 1.04x | 1.03x | 1.10x |
| val | q13@sf30 | 1358.8 | 1.12x | 1.12x | 1.11x |
| val | q18@sf100 | 3918.7 | 1.01x | 1.07x | 1.08x |
| test | q01@sf10 | 167.1 | 1.00x | 0.99x | 1.01x |
| test | q03@sf100 | 1881.8 | 1.18x | 1.18x | 1.18x |
| test | q03@sf3 | 67.6 | 0.96x | 1.05x | 1.57x |
| test | q04@sf100 | 1898.7 | 1.06x | 1.08x | 1.31x |
| test | q05@sf10 | 157.5 | 0.99x | 1.02x | 1.24x |
| test | q05@sf30 | 572.0 | 1.19x | 1.20x | 1.31x |
| test | q06@sf30 | 114.7 | 1.01x | 1.04x | 1.04x |
| test | q07@sf100 | 1789.6 | 1.04x | 1.04x | 1.04x |
| test | q08@sf10 | 126.6 | 0.97x | 1.02x | 1.18x |
| test | q09@sf30 | 1743.8 | 1.33x | 1.35x | 1.75x |
| test | q10@sf3 | 102.3 | 1.00x | 1.07x | 1.18x |
| test | q11@sf1 | 9.5 | 1.05x | 0.99x | 1.05x |
| test | q13@sf10 | 432.8 | 1.11x | 1.11x | 1.14x |
| test | q14@sf1 | 26.4 | 1.05x | 1.03x | 1.08x |
| test | q14@sf100 | 1007.0 | 1.04x | 1.08x | 1.09x |
| test | q18@sf3 | 117.4 | 0.98x | 1.16x | 1.17x |
| test | q19@sf1 | 45.6 | 1.06x | 0.96x | 1.19x |
| test | q19@sf100 | 1944.6 | 1.05x | 1.04x | 1.40x |
| test | q21@sf1 | 84.1 | 1.02x | 0.99x | 1.04x |
| test | q21@sf3 | 207.0 | 0.99x | 1.01x | 1.61x |
| test | q22@sf3 | 64.0 | 0.99x | 1.34x | 2.00x |
| test | q22@sf30 | 312.6 | 1.23x | 1.32x | 2.17x |

The test split is held out: agents never see its queries, and it is not used to accept or reject changes. A gain on train that does not appear on test is overfitting.
