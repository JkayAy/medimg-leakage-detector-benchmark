# Paper 3: final analysis record (14 Nov 2026)

Source of every number below: `analysis/analyze.py` (SHA-256 `7fe85d6455dfd45229451c9cb36b7a252e016471af3a63a02d9847e8376981ee`, commit `013040d`) run on the complete grid (HAM10000 760/760 runs, NIH ChestX-ray14 760/760 runs, all `success`, grid commit `21c5427`) on CPU pod `mwu1r93j1yi934`, 13 Nov 2026 23:19–23:43 UTC. Outputs on the project volume: `/workspace/p3/analysis_final/{ham,nih}/results.json`, `cells.csv`, `holm.json`, `summary.json`; log `/workspace/p3/logs/analysis_final.log`. The pod restarted the script twice after its idle sleep ended (02:06 and 04:28 UTC); all three passes produced identical Holm results, which is a determinism check, not a new analysis. Per-run identifiers for every cell are in `cells.csv` (column `run_ids`) and `/workspace/p3/grid/logs/run_log.csv`.

The confirmatory results are unchanged from the first frozen analysis of 13 Nov (tiers 0–2 complete, `/workspace/p3/analysis_v1`); secondary cells now include all of tiers 3–4.

Estimates are AUROC differences (cleaned or leaky minus reference), mean over seed-paired differences; 95% CI from t(k−1) with seed and patient/lesion-bootstrap standard errors combined (B = 2000). δ = 0.01.

## Runs

| | HAM10000 | NIH ChestX-ray14 |
| --- | --- | --- |
| Runs (success / planned) | 760 / 760 | 760 / 760 |
| Reused (identical training set and seed) | 115 | 113 |
| Logged run time, RTX PRO 4500 Blackwell | 10.7 h | 110.8 h |
| Test set T (images / groups) | 1,606 / 1,494 lesions | 12,768 / 6,162 patients |
| Pool P | 400 | 8,195 |
| Eligible labels | akiec, bcc, bkl, mel, nv | 13 findings (no hernia) |
| Reference macro AUROC on T, 10 seeds, mean (range) | 0.952 (0.948–0.955) | 0.833 (0.831–0.835) |
| Reference external macro AUROC, mean (range) | PAD-UFES-20 0.609 (0.588–0.635) | CheXpert 0.808 (0.780–0.823) |
| Reference ECE / Brier / calibration slope (mean) | 0.026 / 0.044 / 0.83 | 0.009 / 0.039 / 0.90 |
| Linker validation verification AUROC (best epoch) | 0.9985 | 0.9981 |

Reference run IDs: HAM10000 P3-20261111-001 to -005 and P3-20261112-245 to -249 (seeds 0–9); NIH P3-20261112-049 to P3-20261113-073 (10 runs). CheXpert macro AUROC uses five findings with ≥ 20 positives (pneumonia 19 and pneumothorax 16 positives were dropped, as pre-registered).

## Confirmatory tests (Holm over six)

| Test | Raw p | Holm p | Decision |
| --- | --- | --- | --- |
| HAM H1 | 0.0024 | 0.014 | supported |
| HAM H3 | 0.039 | 0.197 | not supported |
| HAM H2 | 0.191 | 0.762 | not supported |
| NIH H3 | 0.235 | 0.762 | not supported |
| NIH H1 | 0.598 | 1.0 | not supported |
| NIH H2 | 0.625 | 1.0 | not supported |

- H1 (hash calibrated, Type 3): HAM 10% 0.0062 (0.0024 to 0.0100), 25% 0.0127 (0.0074 to 0.0180); NIH 10% −0.0002 (−0.0022 to 0.0017), 25% 0.0010 (−0.0013 to 0.0034). Descriptive 1%/5%: HAM −0.0004 / 0.0036; NIH −0.0005 / 0.0002.
- H2 (SelfClean@1k − hash@1k, Type 3 10%): HAM −0.0020 (−0.0069 to 0.0029); NIH 0.0003 (−0.0019 to 0.0025). Recall at 1k: HAM SelfClean 0.041, hash 0.064; NIH SelfClean 0.041, hash 0.020.
- H3 (stratum fixed effects): identifiable on both. Slope b: HAM 0.052 (−0.010 to 0.113); NIH 0.003 (−0.008 to 0.014). Pooled-model sensitivity: HAM 0.029 (0.008 to 0.049); NIH −0.001 (−0.010 to 0.009).
- H3b (recall minus AP, within-rate Spearman, secondary): HAM 0.35 (−0.29 to 0.47), p = 0.82; NIH −0.01 (−0.12 to 0.14), p = 0.59.

## Uncleaned inflation (selected)

| Type, rate | HAM10000 | NIH |
| --- | --- | --- |
| 1 exact, 10% | 0.0047 (−0.0040 to 0.0135) | 0.0061 (0.0017 to 0.0105) |
| 1 exact, 25% | 0.0108 (0.0048 to 0.0169) | 0.0154 (0.0113 to 0.0195), inflation survives |
| 2 perturbed, 25% | 0.0062 (0.0019 to 0.0104) | 0.0073 (0.0038 to 0.0109) |
| 3 same patient/lesion, 10% | 0.0042 (0.0000 to 0.0083) | 0.0001 (−0.0023 to 0.0024) |
| 3 same patient/lesion, 25% | 0.0128 (0.0082 to 0.0175) | 0.0012 (−0.0012 to 0.0035) |
| 4 donor control, 25% | −0.0025 (−0.0066 to 0.0016) | 0.0004 (−0.0024 to 0.0032) |

Null branch (upper bound of uncleaned inflation < δ at every rate): HAM no for all types; NIH no for Types 1 and 2, yes for Type 3 (upper bound 0.0035).

## Exposed subset (Type 3, leaked groups only)

HAM: uncleaned 0.039 / 0.050 / 0.039 at 5/10/25%; after hash 0.045 / 0.055 / 0.039; after SelfClean 0.047 / 0.061 / 0.039 (all lower bounds > 0; most classed "inflation survives"). NIH: all between −0.001 and 0.002, all "cleaning works".

## Detector recall at calibrated thresholds (Type 3)

HAM (1/5/10/25%): fastdup 0.10/0.11/0.10/0.09; linker 0.09/0.06/0.06/0.06; hash 0.01/0.03/0.04/0.04; SelfClean ≤ 0.006; pHash+emb, CleanVision ≤ 0.003. NIH: linker 0.32/0.32/0.31/0.32; fastdup 0.02–0.04; SelfClean 0.007–0.009; hash, pHash+emb, CleanVision ≤ 0.001. Type 1: hash and SelfClean recall 1.0 on both. Type 2: HAM hash about 0.40, SelfClean about 0.01; NIH hash about 0.05, SelfClean about 0.03. At Type 3 10%, precision / mean flagged / mean clean removed: HAM hash 0.11 / 59.5 / 52.9, fastdup 0.41 / 38.4 / 22.4, linker 0.48 / 19.0 / 9.8, SelfClean 1.0 / 1.0 / 0; NIH linker 0.71 / 558 / 159, fastdup 0.29 / 117 / 82, SelfClean 0.10 / 108 / 97. Jaccard overlap of flagged sets (Type 3 10%, mean over seeds) ≤ 0.12 for every detector pair on both datasets.

## Controls

- Rate 0 TOST: all six detectors equivalent on both datasets.
- Donor vs reference: equivalent at 10% and 25% on both.
- Unexposed subset: equivalent in all 12 cells on both.
- Cleanlab vs random (negative control): equivalent at 10% (all budgets) on both; at 25% not equivalent at any budget on HAM10000 (0.5, 1 and 2 × k) and at 2 × k on NIH. Cleanlab left less inflation than random there (HAM −0.0083 at 1k, −0.0104 at 2k; NIH −0.0123 at 2k). The negative control failed at 25%.
- Size-adjusted (cleaned − size control): HAM hash 0.0054 (10%), 0.0126 (25%); NIH all within ±0.002.
- Composition-adjusted (Type 3 − donor): HAM uncleaned 0.0022 (10%), 0.0153 (25%); NIH ≤ 0.0008.
- Calibration (hash, Type 3 10%, vs reference): HAM ECE +0.003 (−0.003 to 0.008), Brier −0.002 (−0.004 to −0.0004); NIH ECE 0.000, Brier 0.000.
- H5 external TOST (uncleaned Type 3): not equivalent at any rate on either dataset (90% intervals about ±0.012–0.020 wide); inconclusive, not evidence of change.
