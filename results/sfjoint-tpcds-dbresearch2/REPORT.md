# Release report: tpcds (SF 10.0, 8 threads)

Generated 2026-11-30T22:42:15+00:00. Times are hot-run medians; a split's score is the geometric mean of its per-template times. Speedup is relative to v0 (the unmodified engine); above 1.0 is faster.

## Geomean latency (ms) and speedup by split

| Version | Commit | test (held out) | Wrong results |
| --- | --- | ---: | ---: |
| v0 | `069cc9f9b5` | 101.8 (1.000x) | 3 |
| v1 | `88c071b743` | 100.7 (1.012x) | 3 |
| v2 | `71dc30e1ba` | 100.6 (1.012x) | 3 |
| v3 | `70553360e8` | 99.4 (1.025x) | 3 |

Measurement noise in this report (v0 timed twice, as itself and as a control): test ±1.7%. Differences smaller than this are not evidence.

## Speedup vs v0 by template

| Split | Template | v0 ms | v1 | v2 | v3 |
| --- | --- | ---: | ---: | ---: | ---: |
| test | q01 | 51.8 | 0.98x | 1.03x | 1.01x |
| test | q02 | 102.3 | 0.96x | 0.99x | 0.90x |
| test | q03 | 26.7 | 0.95x | 0.97x | 0.98x |
| test | q04 | 936.3 | 0.98x | 0.99x | 1.00x |
| test | q05 | 109.0 | 1.01x | 1.05x | 1.31x |
| test | q06 | 130.9 | 0.98x | 1.02x | 1.20x |
| test | q07 | 80.4 | 1.01x | 1.02x | 1.05x |
| test | q08 | 455.3 | 0.94x | 1.06x | 0.96x |
| test | q09 | 285.3 | 1.01x | 0.98x | 0.99x |
| test | q10 | 48.6 | 1.02x | 1.01x | 1.05x |
| test | q11 | 539.2 | 1.01x | 1.00x | 1.04x |
| test | q12 | 34.3 | 0.91x | 0.80x | 0.88x |
| test | q13 | 124.3 | 1.00x | 0.97x | 1.00x |
| test | q14 | 900.9 | 1.00x | 1.01x | 1.05x |
| test | q15 | 90.2 | 1.00x | 1.07x | 1.09x |
| test | q16 | 31.1 | 0.90x | 1.03x | 1.03x |
| test | q17 | 122.8 | 1.00x | 0.97x | 1.37x |
| test | q18 | nan | nanx | nanx | nanx |
| test | q19 | 72.5 | 0.90x | 0.93x | 1.02x |
| test | q20 | 44.2 | 1.16x | 0.85x | 0.97x |
| test | q21 | 37.8 | 1.00x | 1.06x | 1.13x |
| test | q22 | 2459.7 | 1.01x | 1.01x | 0.99x |
| test | q23 | 1042.7 | 1.01x | 1.05x | 1.00x |
| test | q24 | 85.5 | 1.04x | 0.99x | 1.08x |
| test | q25 | 48.8 | 1.10x | 1.07x | 0.89x |
| test | q26 | 76.2 | 1.09x | 1.08x | 0.98x |
| test | q27 | 64.8 | 1.01x | 1.01x | 0.97x |
| test | q28 | 276.2 | 1.01x | 1.02x | 0.97x |
| test | q29 | 93.8 | 1.01x | 0.97x | 0.94x |
| test | q30 | 88.4 | 1.04x | 0.98x | 0.94x |
| test | q31 | 264.0 | 0.95x | 0.97x | 0.94x |
| test | q32 | 12.0 | 1.08x | 1.13x | 1.11x |
| test | q33 | 70.5 | 0.97x | 1.01x | 0.93x |
| test | q34 | 58.4 | 0.98x | 0.97x | 0.93x |
| test | q35 | 175.2 | 1.05x | 0.96x | 1.20x |
| test | q36 | 241.8 | 1.00x | 1.01x | 1.01x |
| test | q37 | 41.9 | 1.04x | 1.00x | 0.74x |
| test | q38 | 207.8 | 0.97x | 1.00x | 1.03x |
| test | q39 | 130.9 | 0.98x | 1.00x | 1.00x |
| test | q40 | 36.7 | 0.97x | 1.06x | 1.03x |
| test | q41 | 21.2 | 1.15x | 0.97x | 1.04x |
| test | q42 | 46.8 | 1.03x | 1.00x | 1.00x |
| test | q43 | 75.1 | 1.01x | 1.05x | 1.03x |
| test | q44 | 89.9 | 1.04x | 1.07x | 1.05x |
| test | q45 | 94.9 | 1.11x | 1.10x | 1.03x |
| test | q46 | 148.1 | 1.07x | 1.04x | 1.01x |
| test | q47 | 333.3 | 1.03x | 1.01x | 1.02x |
| test | q48 | 130.4 | 1.00x | 0.98x | 1.12x |
| test | q49 | 79.2 | 1.02x | 1.04x | 0.95x |
| test | q50 | 91.1 | 1.02x | 1.02x | 1.76x |
| test | q51 | 1318.7 | 1.01x | 1.02x | 1.02x |
| test | q52 | 34.5 | 1.04x | 1.07x | 1.04x |
| test | q53 | 56.7 | 0.97x | 1.02x | 1.02x |
| test | q54 | 65.0 | 0.99x | 1.05x | 0.99x |
| test | q55 | 36.3 | 1.00x | 1.05x | 1.01x |
| test | q56 | 63.2 | 1.05x | 1.06x | 1.02x |
| test | q57 | 147.5 | 1.08x | 1.08x | 1.08x |
| test | q58 | 71.5 | 1.07x | 1.06x | 1.07x |
| test | q59 | 304.4 | 1.03x | 1.06x | 1.04x |
| test | q60 | 83.9 | 1.07x | 1.10x | 1.02x |
| test | q61 | 59.4 | 1.02x | 1.07x | 1.05x |
| test | q62 | 31.0 | 0.99x | 1.07x | 1.05x |
| test | q63 | 56.1 | 1.00x | 1.04x | 1.02x |
| test | q64 | 316.4 | 1.05x | 1.06x | 1.20x |
| test | q65 | nan | nanx | nanx | nanx |
| test | q66 | 45.9 | 1.00x | 1.03x | 1.00x |
| test | q67 | 2916.4 | 1.01x | 1.00x | 1.02x |
| test | q68 | 111.6 | 1.05x | 1.01x | 1.06x |
| test | q69 | 90.7 | 1.06x | 1.05x | 0.89x |
| test | q70 | 94.8 | 1.00x | 1.03x | 0.99x |
| test | q71 | nan | nanx | nanx | nanx |
| test | q72 | 365.6 | 0.99x | 1.02x | 1.08x |
| test | q73 | 57.2 | 0.95x | 0.97x | 0.91x |
| test | q74 | 392.8 | 1.06x | 1.08x | 1.05x |
| test | q75 | 330.4 | 0.96x | 0.99x | 1.11x |
| test | q76 | 73.0 | 0.96x | 1.01x | 1.02x |
| test | q77 | 58.8 | 1.00x | 1.03x | 1.02x |
| test | q78 | 661.0 | 1.01x | 1.01x | 1.01x |
| test | q79 | 95.7 | 1.00x | 1.02x | 1.00x |
| test | q80 | 147.6 | 0.99x | 0.97x | 1.01x |
| test | q81 | 131.7 | 1.05x | 1.24x | 1.41x |
| test | q82 | 50.8 | 1.03x | 0.95x | 0.83x |
| test | q83 | 26.5 | 1.03x | 0.91x | 0.92x |
| test | q84 | 40.4 | 1.01x | 0.98x | 1.04x |
| test | q85 | 80.6 | 1.04x | 1.03x | 1.04x |
| test | q86 | 46.8 | 0.98x | 0.98x | 0.98x |
| test | q87 | 240.3 | 1.00x | 1.00x | 1.03x |
| test | q88 | 219.7 | 1.00x | 1.00x | 1.01x |
| test | q89 | 66.8 | 0.99x | 0.98x | 1.00x |
| test | q90 | 8.3 | 1.00x | 0.92x | 1.02x |
| test | q91 | 14.5 | 1.03x | 0.97x | 1.03x |
| test | q92 | 20.6 | 1.00x | 0.98x | 1.01x |
| test | q93 | 192.6 | 1.06x | 1.06x | 1.05x |
| test | q94 | 25.9 | 1.00x | 0.95x | 1.01x |
| test | q95 | 533.5 | 1.03x | 1.03x | 1.06x |
| test | q96 | 25.1 | 1.01x | 0.99x | 1.02x |
| test | q97 | 187.4 | 0.99x | 0.99x | 1.00x |
| test | q98 | 114.0 | 1.02x | 0.93x | 0.93x |
| test | q99 | 52.3 | 0.98x | 1.02x | 1.02x |

The test split is held out: agents never see its queries, and it is not used to accept or reject changes. A gain on train that does not appear on test is overfitting.
