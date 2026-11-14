# Failure modes and detection (seed for a clinical hazard log; research evidence only)

Each item: the failure, its consequence for an evaluation, how it would be detected, and the evidence from this study.

| # | Failure mode | Consequence | Detection | Evidence (manuscript / tables) |
| --- | --- | --- | --- | --- |
| F1 | Same-patient or same-lesion images remain after automated deduplication | Test performance inflated for the affected patients; local validation looks better than deployment | Patient-level split by verified identifier; purpose-trained patient linker as a screen | Recall ≤ 0.11 (HAM10000), ≤ 0.06 for generic tools on NIH (Table 2); exposed-subset inflation 0.04–0.06 on HAM10000 (Table S7) |
| F2 | Detector threshold calibrated on one leakage mix used on another | Precision collapses; many clean images removed or leaks missed | Measure precision on a labelled sample of flagged pairs before removal | Hash precision 0.11 on HAM10000 Type 3 against 0.91 at calibration (Tables S2, S5) |
| F3 | Default tool cut-offs remove large numbers of clean images | Training-set shrinkage and distribution shift | Report flagged counts and inspect samples | fastdup default flagged about 12% of NIH training images, precision 0.03 (Table S5) |
| F4 | Targeted removal (label-issue ranking) removes informative training data | Performance falls; can be mistaken for removed inflation | Compare with random removal of the same size and with the reference | Cleanlab at 25% lowered NIH AUROC by 0.007–0.013 against the reference (Table S8) |
| F5 | Cleaning changes training-set composition | Apparent inflation or deflation unrelated to leakage | Size-matched and donor composition controls | Controls did not explain the HAM10000 residual (Table S7) |
| F6 | Exact or perturbed copies of test images in training | Inflation up to 0.015 AUROC at 25% (NIH) | Exact hashing finds exact copies; perturbed copies need perceptual or embedding similarity with checked thresholds | Recall 1.0 for exact copies; 0.01–0.40 for perturbed copies (Table S5) |
| F7 | Dataset-specific behaviour assumed to transfer | Over- or under-estimating the risk of leakage on a new dataset | Run the injection benchmark on the local dataset | Same-patient leakage inflated HAM10000 but not NIH (Table 1) |
