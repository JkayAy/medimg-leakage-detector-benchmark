# Deviations log (Paper 3)

Any change from the frozen pre-registration note is recorded here with the date and reason, before the affected results are used.

| Date | Section changed | Change | Reason | Results affected |
| --- | --- | --- | --- | --- |
| (none; pre-registration not yet frozen) | | | | |

Pre-freeze version history (not deviations): v0.1 drafted 8 Nov 2026; v0.2 on 8 Nov 2026 recorded author decisions on external datasets, injection rates, margin, threshold rule, Holm correction, classifiers and seeds, and CheXpert uncertain-label policy.
Pre-freeze v0.4 (8 Nov 2026, author-approved): 3 seeds with pre-registered escalation rule; 25% NIH patient subset; detectors reduced to baseline, SelfClean, CleanVision, fastdup (Type 3 only), linker; embedding detector dropped; Cleanlab control at Type 3, 10% only. Reason: GPU cost.
Pre-freeze v0.5 (8 Nov 2026, author instruction: "quality, acceptability, publishability and novelty, not cost"): v0.4 cost cuts withdrawn. Full NIH and HAM10000, 5 seeds, full detector set including the embedding detector, full 118-condition grid, Cleanlab control at all cells. No results existed at either version.
Pre-freeze v0.6 (10 Nov 2026, author-approved): one threshold per detector kept; achieved precision and clean removals reported per condition; default-threshold sensitivity analysis added; dry run disclosed (section 5.6). Prompted by dry run 10, which showed calibrated precision does not carry over to single-type conditions. No hypothesis, rate, detector, classifier, metric or delta changed.
Pre-freeze v0.6 (11 Nov 2026, author-approved): 10 seeds for the 13 primary H1/H2 conditions per dataset, and the H1/H2 interval defined as seed SE and paired-bootstrap SE combined in quadrature. Prompted by the pilot-free power check; no test-set numbers were used. Cross-split exclusion rule fixed (section 7).

## 2026-11-10: SelfClean anomaly mode disabled (pre-freeze, implementation)

SelfClean 0.0.39 turns on PyTorch autograd anomaly detection unconditionally (base_trainer.py line 95). Profiling (timing test 8, docs/compute_estimate.md) showed it takes about 95% of training time on our set-up. We disable it before SelfClean builds its trainer. Anomaly detection only adds debugging checks and stack traces, so the model's computation is unchanged. Every SelfClean run logs whether anomaly mode was on. Reason: makes full-dataset SelfClean fits feasible without changing the method.

## 2026-11-10: SelfClean and fastdup scored by max-cosine of their embeddings (pre-freeze; author approved 10 Nov)

SelfClean's own ranking builds an all-pairs distance matrix (N² values, about 12.6 billion for NIH), which is infeasible at our scale. fastdup's similarity table is an approximate k-nearest-neighbour list, which can miss the nearest test image. For both tools we keep each tool's representation: SelfClean's DINO backbone, fitted once per dataset on the fixed image pool, and fastdup's built-in feature model. We then score every training image by its exact maximum cosine similarity to T. This is the same rule used by the pHash+embedding detector. The paper will state this as "tool representation, common scoring rule", not as running each tool end to end. Code: `scripts/selfclean_embed.py`, `scripts/fastdup_embed.py`, `src/medimg_leakage/detectors/precomputed.py`.
