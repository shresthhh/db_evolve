# Release report: tpcds (SF 10.0, 8 threads)

Generated 2026-11-30T23:20:57+00:00. Times are hot-run medians; a split's score is the geometric mean of its per-template times. Speedup is relative to v0 (the unmodified engine); above 1.0 is faster.

## Geomean latency (ms) and speedup by split

| Version | Commit | test (held out) | Wrong results |
| --- | --- | ---: | ---: |
| v0 | `069cc9f9b5` | 99.5 (1.000x) | 3 |
| v1 | `3745f99371` | 94.2 (1.056x) | 3 |

Measurement noise in this report (v0 timed twice, as itself and as a control): test ±0.5%. Differences smaller than this are not evidence.

## Speedup vs v0 by template

| Split | Template | v0 ms | v1 |
| --- | --- | ---: | ---: |
| test | q01 | 48.3 | 1.10x |
| test | q02 | 101.3 | 0.98x |
| test | q03 | 26.3 | 1.00x |
| test | q04 | 939.6 | 1.07x |
| test | q05 | 106.9 | 1.07x |
| test | q06 | 130.6 | 1.07x |
| test | q07 | 81.6 | 1.10x |
| test | q08 | 457.9 | 0.91x |
| test | q09 | 288.7 | 1.40x |
| test | q10 | 47.7 | 1.10x |
| test | q11 | 536.6 | 1.06x |
| test | q12 | 32.5 | 0.82x |
| test | q13 | 121.3 | 1.01x |
| test | q14 | 900.6 | 1.02x |
| test | q15 | 90.4 | 1.10x |
| test | q16 | 30.2 | 1.09x |
| test | q17 | 124.4 | 1.06x |
| test | q18 | nan | nanx |
| test | q19 | 72.2 | 1.02x |
| test | q20 | 33.0 | 0.77x |
| test | q21 | 38.4 | 1.11x |
| test | q22 | 2453.3 | 1.00x |
| test | q23 | 1041.0 | 1.02x |
| test | q24 | 76.5 | 1.32x |
| test | q25 | 42.7 | 0.79x |
| test | q26 | 70.3 | 0.83x |
| test | q27 | 65.7 | 1.10x |
| test | q28 | 269.0 | 1.18x |
| test | q29 | 95.6 | 1.18x |
| test | q30 | 98.8 | 1.11x |
| test | q31 | 255.7 | 1.08x |
| test | q32 | 10.6 | 1.06x |
| test | q33 | 69.5 | 1.17x |
| test | q34 | 59.4 | 1.01x |
| test | q35 | 174.0 | 1.04x |
| test | q36 | 240.1 | 1.09x |
| test | q37 | 42.7 | 0.98x |
| test | q38 | 207.6 | 1.04x |
| test | q39 | 130.5 | 1.00x |
| test | q40 | 36.3 | 0.99x |
| test | q41 | 19.8 | 1.34x |
| test | q42 | 43.7 | 1.04x |
| test | q43 | 68.6 | 1.00x |
| test | q44 | 83.9 | 1.18x |
| test | q45 | 91.0 | 1.14x |
| test | q46 | 135.4 | 0.95x |
| test | q47 | 319.6 | 0.97x |
| test | q48 | 128.0 | 1.03x |
| test | q49 | 76.6 | 1.17x |
| test | q50 | 88.7 | 2.18x |
| test | q51 | 1282.9 | 1.00x |
| test | q52 | 33.1 | 1.09x |
| test | q53 | 56.4 | 1.02x |
| test | q54 | 61.4 | 1.01x |
| test | q55 | 35.9 | 1.07x |
| test | q56 | 59.9 | 1.07x |
| test | q57 | 138.3 | 0.96x |
| test | q58 | 67.7 | 1.08x |
| test | q59 | 289.6 | 0.96x |
| test | q60 | 75.4 | 1.03x |
| test | q61 | 56.2 | 1.06x |
| test | q62 | 29.4 | 1.00x |
| test | q63 | 54.3 | 1.05x |
| test | q64 | 309.4 | 1.19x |
| test | q65 | nan | nanx |
| test | q66 | 44.3 | 0.98x |
| test | q67 | 2861.4 | 1.01x |
| test | q68 | 106.1 | 1.04x |
| test | q69 | 92.7 | 1.13x |
| test | q70 | 98.7 | 1.34x |
| test | q71 | nan | nanx |
| test | q72 | 354.6 | 0.99x |
| test | q73 | 59.2 | 1.06x |
| test | q74 | 359.6 | 1.09x |
| test | q75 | 327.6 | 0.97x |
| test | q76 | 72.4 | 1.02x |
| test | q77 | 57.0 | 1.06x |
| test | q78 | 661.5 | 1.01x |
| test | q79 | 94.0 | 1.03x |
| test | q80 | 145.1 | 1.03x |
| test | q81 | 115.5 | 1.02x |
| test | q82 | 50.7 | 1.09x |
| test | q83 | 30.0 | 0.97x |
| test | q84 | 40.8 | 1.13x |
| test | q85 | 78.5 | 1.01x |
| test | q86 | 49.1 | 1.03x |
| test | q87 | 244.2 | 1.06x |
| test | q88 | 219.5 | 1.15x |
| test | q89 | 67.0 | 1.04x |
| test | q90 | 8.4 | 1.01x |
| test | q91 | 14.5 | 1.25x |
| test | q92 | 22.1 | 1.17x |
| test | q93 | 195.4 | 1.01x |
| test | q94 | 24.6 | 1.03x |
| test | q95 | 538.7 | 1.03x |
| test | q96 | 25.5 | 1.22x |
| test | q97 | 187.4 | 1.02x |
| test | q98 | 107.6 | 0.87x |
| test | q99 | 50.0 | 0.91x |

The test split is held out: agents never see its queries, and it is not used to accept or reject changes. A gain on train that does not appear on test is overfitting.
