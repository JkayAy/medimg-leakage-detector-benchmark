# Pre-registration note: Paper 3 (v0.6 DRAFT, not frozen)

Working title: **How much leakage inflation survives automated cleaning? A controlled benchmark of leakage detectors for medical image classifiers**

Author: Ayodele Kolawole. Target freeze: about 20 Nov 2026. Target submission: 31 Jan 2027.
Status: draft. Design decisions 1-5 accepted by the author on 8 Nov 2026 (marked **[DECIDED 8 Nov]**). Remaining open items are listed in section 10. Items marked **UNVERIFIED** have not been checked at source. No grid experiments have been run. One pre-freeze dry run has been run; see section 5.6.

Follows the programme evaluation protocol v1.0 (1 Nov 2026). Deviations after freezing go in `deviations_log.md`.

## 1. Research question

Given a detector's recall on real same-patient / same-lesion links, how much classifier AUROC inflation remains after automated cleaning, relative to a split by verified ID, and does the detector's ranking performance (AP) predict that residual?

v0.3 reframing (8 Nov 2026, after full-text novelty check, see `docs/related_work.md`): prior work already shows that leakage inflates performance (Vasinkova et al. 2026; Nguyen 2026; Huang et al. 2026) and that hash screens have low recall on same-patient pairs (Huang et al. 2026). The closest study, Nguyen (J Imaging Inform Med 2026), measures inflation with one fixed three-hash deduplication pipeline switched on or off on chest X-ray (TB). No study we found compares several detectors, quantifies the residual inflation each leaves against a verified-ID reference, or links detector recall/AP to that residual, across two modalities. That link is the main estimand. Novelty claims use 'we found no study that', never 'first'.

Distinctness from other papers in the programme: Paper 1 asks how much of a cross-dataset generalisation gap leakage removal explains. This paper asks how well detectors remove leakage, measured by the inflation left behind. Real data is used to calibrate detectors and ground truth, not to make generalisation claims.

Overlap guard with Paper 1 (both use NIH ChestX-ray14): Paper 3's headline is residual inflation after detector cleaning and its relation to detector recall. Paper 3 does not report a leaky-versus-clean NIH split comparison as a headline result, uses its own split files and run IDs (P3-), and reuses no Paper 1 code, checkpoints or results. Paper 1 is cited for the decomposition question.

## 2. NHS problem addressed

Sources checked 8 Nov 2026:
- NHS England's AI Diagnostic Fund gives £21 million to 12 imaging networks, covering 64 NHS trusts. It prioritises "tools that can support clinicians to analyse chest X-Rays" (NHS Transformation Directorate, AI Diagnostic Fund page).
- NICE's early value assessment HTE12 covers AI-derived software that analyses chest X-rays for suspected lung cancer in primary care referrals. It relies on an evidence generation plan, with in-service evaluations at funded trusts meant to fill its evidence gaps.

**Problem statement.** Trusts that are selecting and evaluating chest X-ray AI tools, and the evaluations that inform NICE, depend partly on published and locally re-measured performance figures. Leakage between training and test data can inflate those figures. Automated duplicate and cleaning tools are a natural safeguard, and this study measures how much inflation such tools leave behind. That tells evaluators how far a "cleaned" result can be trusted and what to check when curating a local validation set.

The study does not claim that any vendor's or trust's figures are inflated. No NHS statistics beyond the two quoted sources are used.

## 3. Hypotheses

- **H1 (primary).** After cleaning with the hash-only baseline, residual inflation is greater than zero at every injected rate above 0 for same-patient (non-identical) leakage, with the 95% interval excluding 0.
- **H2 (primary).** A learned-embedding detector (SelfClean, pre-specified) leaves less residual inflation than the hash-only baseline on same-patient/same-lesion leakage. Reported as a paired difference with interval.
- **H3 (primary, new in v0.3).** Residual inflation decreases with detector recall on real same-patient / same-lesion links, and detector AP is a weaker predictor of residual inflation than recall at the operating threshold. Estimated as the slope of residual inflation on recall across detector x rate cells (Type 3 leakage), with bootstrap interval; AP vs recall compared by Spearman correlation with residual inflation.
- **Null-result branch (pre-registered).** Prior work reports little or no inflation from exact duplicates (Vangala et al. 2026). If uncleaned inflation for a leakage type has an upper 95% bound below delta, that type is reported as 'no material inflation' and excluded from H1-H3 for that type; this is a reportable finding, not a failure.
- **H4 (exploratory).** Residual leakage worsens calibration (ECE, Brier) on the fixed test set, and residual inflation differs by subgroup (age band, sex).
- **Negative controls.** At rate 0 (no leakage), cleaning must not change test AUROC beyond seed noise. Cleanlab (label errors only) should not reduce same-patient inflation.

No causal claim is made beyond the controlled injection design. Language elsewhere is associational.

## 4. Data

Public datasets only. Source, version, licence and commercial-use status go in `registers/dataset_register.csv` before any download. Licences of NIH ChestX-ray14, HAM10000, CheXpert v1.0 and PAD-UFES-20 were verified at source on 8 Nov 2026; ISIC 2019 is not used.

- Chest: NIH ChestX-ray14, using patient ID as ground truth for same-patient leakage.
- Skin: HAM10000, using lesion_id as ground truth for same-lesion leakage.
- **[DECIDED 8 Nov] External validation.** Programme standard requires at least one dataset from a different institution. CheXpert v1.0 for chest (chosen 8 Nov 2026 over CheXpert Plus: same source images, radiologist-labelled validation and test sets, and the version most prior work reports; Plus adds reports and DICOM we do not need) and PAD-UFES-20 for skin (check overlap with HAM10000 sources and ISIC before using any ISIC-derived set as external). Role: confirm that the residual-inflation pattern is not specific to one source dataset, and report internal and external side by side. CheXpert's research use agreement prohibits derivative works and redistribution, so CheXpert is used for external evaluation only, is never trained on, and no CheXpert images, derived images or split lists are published (only the script that regenerates them).
- Label policy: shared label set across internal and external, mapping written down and reviewed against each dataset's documentation before any training. **[DECIDED 11 Nov, v0.6: author approved the mappings]** Chest: the seven findings named in both NIH and CheXpert (Atelectasis, Cardiomegaly, Consolidation, Edema, Pleural Effusion = NIH Effusion, Pneumonia, Pneumothorax), evaluated on CheXpert's radiologist-labelled frontal validation and test images; macro AUROC over the seven, per-label results flagged unreliable below 50 positives. Skin: PAD-UFES-20 ACK→akiec, BCC→bcc, MEL→mel, NEV→nv, SEK→bkl; one-vs-rest AUROC on these five HAM classes. SCC has no HAM10000 class (HAM's akiec covers actinic keratosis and intraepithelial carcinoma, not invasive SCC), so SCC images are excluded in the primary analysis and mapped to akiec in a sensitivity analysis. Every trained model is evaluated on its external set in the same run, with the same checkpoint (`experiment.evaluate_external`); grid runs refuse to start without the external cache. **[DECIDED 8 Nov]** CheXpert uncertain labels: primary policy is to exclude uncertain labels from both training loss and evaluation for that label (U-Ignore). Treating uncertain as negative (U-Zeros) and as positive (U-Ones) are reported as sensitivity analyses. The policy is not chosen using test results.
- Commercial use: HAM10000 and ISIC-derived sets are non-commercial if the licence is confirmed. Derived models are therefore research-only. Recorded in the register.

## 5. Design

### 5.1 Reference split (leakage-free)
**[DECIDED 8 Nov, v0.5: quality over cost]** NIH ChestX-ray14 and HAM10000 are used in full (no subset). The v0.4 25% subset is withdrawn.
1. Split by patient (NIH) or lesion (HAM10000) into train / validation / test with a fixed seed. Files hashed and committed.
2. For test patients, a fixed subset of images is the **test set T**. Their remaining images form a **pool P** that is excluded from the reference train set.
3. Reference classifier: trained on the reference train set, evaluated on T. Gives AUROC_ref.

### 5.2 Leakage injection (known ground truth)
Leaky variants L(type, rate) add images from the test side into the training set. T is never changed.
- **Type 1, exact duplicate:** copies of test images.
- **Type 2, perturbed near-duplicate:** copies with fixed perturbations (re-encoding, resize, small crop, brightness/contrast), parameters logged.
- **Type 3, real same-patient / same-lesion:** images drawn from pool P (different image, same patient/lesion). This is the natural case and the one detectors are weakest at.
- **Rates:** 0, 1, 5, 10 and 25 per cent of |T|, drawn once per seed with a logged seed. Rate 0 is the negative control. **[DECIDED 8 Nov]**

### 5.3 Cleaning
Each detector scores train-to-test pairs. Train images flagged above the detector's threshold are removed from the training set. The test set stays fixed.
- **Threshold rule (fixed now):** chosen on a separate calibration split with its own injected leakage, never on T. **[DECIDED 8 Nov]** Rule: the threshold with the highest recall on ground-truth leakage pairs subject to precision of at least 0.9 on the calibration split. If no threshold reaches precision 0.9, the detector is reported at its highest-precision threshold and flagged. Report results across the full threshold range as a sensitivity analysis.
- Report the number of images removed, and how many of them were clean (cost of cleaning).
- **[DECIDED 10 Nov, v0.6] One threshold per detector and dataset.** The calibration mix (Types 1–3, 10% each) and the precision-0.9 rule above are kept, and the same threshold is used in every condition. A user of a cleaning tool does not know which kind of leakage their data contains, so a type-specific threshold would not be realistic. The precision of 0.9 holds on the calibration mix only; it is not guaranteed in any single condition, because precision depends on the leakage type and its prevalence.
- **[DECIDED 10 Nov, v0.6] Achieved precision reported for every condition**: precision, recall, images flagged, true leaks removed and clean images removed, computed against the injected ground truth of that condition's training set. This describes the cleaning; it is not used to choose anything.
- **[DECIDED 10 Nov, v0.6] Default-threshold sensitivity analysis.** Each detector is also run at its tool's own documented default cut-off, where one exists. Defaults are recorded with source in `registers/detector_register.csv` (read from released source on 11 Nov 2026: CleanVision 0.9 on our score, fastdup 0.96; that fastdup similarity equals our cosine is **UNVERIFIED**). Detectors without a documented default (own baseline, linker, embedding-scored tools) are covered by the full-threshold-range analysis above. The primary analysis stays the calibrated threshold. **[11 Nov, v0.6]** Scope: CleanVision and fastdup at their defaults over all 3 types × 5 rates, seeds 0–4 (30 conditions, 150 runs per dataset; cleaned sets identical to a calibrated-threshold run are reused, not retrained).

### 5.4 Detectors (see `registers/detector_register.csv`)
**[DECIDED 8 Nov, v0.5: quality over cost]** Baseline: SHA-256 exact match plus pHash with a Hamming threshold. Benchmarked: pHash + pretrained-embedding similarity, SelfClean, fastdup, CleanVision, and a re-implemented siamese patient-verification linker. Negative control: Cleanlab (label errors only), at all leakage types and rates.

**Condition grid (v0.5).** Full grid: all 7 detectors × 3 leakage types × 5 rates (0, 1, 5, 10, 25%), plus 1 reference and 12 uncleaned leaky conditions, for 118 conditions per dataset. Runs whose cleaned training set is byte-identical to another condition's (same training-set hash) are reused, not repeated; this is logged. **[11 Nov, v0.6]** Task list: `scripts/grid_plan.py` (655 main-grid runs + 150 sensitivity runs per dataset), run in tier order: primary conditions seeds 0–4, primary seeds 5–9, rest of the main grid, sensitivity. Grid runs are refused by the code until `docs/prereg/FROZEN.md` exists.

**Detector fitting.** Each detector is fitted once per dataset on the fixed image pool. Injected images are then scored by inference, so redrawing an injection needs no refitting. This departs from SelfClean's default per-dataset use and is stated as such. Versions, code licences and weight licences are recorded and verified before use.

### 5.5 Classifiers
One pre-specified architecture per modality, same recipe for every condition: **[DECIDED 8 Nov]** DenseNet-121 (chest) and ResNet-50 (skin), ImageNet-pretrained (weight source and licence recorded), fine-tuned. **[DECIDED 8 Nov, v0.5: quality over cost]** 5 seeds per condition (seeds 0–4). **[DECIDED 11 Nov, v0.6]** 10 seeds (0–9) for the 13 primary conditions behind H1 and H2 on each dataset: the reference, and Type 3 at 1, 5, 10 and 25% with no cleaning, the hash baseline and SelfClean. The reason is the pilot-free power check (`docs/power_check.md`). The seed count is fixed in advance and does not depend on any result. The v0.4 3-seed escalation rule is withdrawn. Hyperparameters tuned on validation only, with the same budget for every condition. Early stopping and checkpoint choice on validation only. No tuning on T. Compute is booked after Paper 2's pod has stopped.

### 5.6 Pre-freeze dry run (disclosure)
On 10 Nov 2026, before freeze, one dry run (runs P3-20261110-001 to -013, marked NOT REPORTABLE) checked the pipeline end to end on the real reference split: one seed, Type 3 at 10%, all detectors on HAM10000 and three on NIH. It evaluated classifiers on T. Its numbers are not used for any analysis, and nothing in sections 3, 5.2, 5.4, 5.5 or 6 (hypotheses, rates, detector set, classifiers, metrics, delta) was changed in response to them. Changes that followed it are limited to engineering and reporting:
- the Cleanlab control's logistic regression uses precomputed ImageNet features with a per-fold scaler and PCA (256 components), for run time;
- per-condition achieved precision and the default-threshold sensitivity analysis (section 5.3), because the dry run showed that calibrated precision does not carry over to single-type conditions. The threshold rule itself is unchanged.
Dry-run runs are kept in the run log, excluded from all results, and listed in the paper's methods. Timings are in `docs/compute_estimate.md`.

## 6. Metrics and success measures

**Primary outcome.** Residual inflation = AUROC(trained on cleaned L) minus AUROC_ref, on T. Chest: macro AUROC over the shared label set. Skin: macro AUROC. Also report uncleaned inflation = AUROC(trained on L, no cleaning) minus AUROC_ref, and the **retained fraction** = residual / uncleaned.

**Secondary.** Detector-level precision, recall and AP against ground-truth leakage pairs, recall at fixed precision, images removed, and achieved precision and clean images removed in every condition (section 5.3). Calibration on T: reliability diagram (15 bins), ECE, Brier, slope and intercept. Subgroups: age band and sex (both datasets), plus site/scanner where available. Subgroups with fewer than 50 positives are flagged and not interpreted.

**Uncertainty.** Patient-level bootstrap, 2,000 resamples, 95% percentile intervals on every metric. Paired bootstrap for detector comparisons. Seed variation reported separately. **[DECIDED 11 Nov, v0.6]** For H1, H2 and the null-result branch, the cell estimate is the mean over seeds of the seed-paired differences (same seed in both conditions). Its 95% interval combines the seed standard error (t quantile, k − 1 degrees of freedom) and the paired patient-bootstrap standard error on T in quadrature, as in `docs/power_check.md`.

**Success thresholds (fixed before experiments). [DECIDED 8 Nov]** Practical margin delta = 0.01 AUROC.
- The study supports "inflation survives cleaning" for a detector/cell if the lower bound of residual inflation exceeds delta.
- It supports "cleaning works" for a cell if the upper bound is below delta.
- Cells between are reported as inconclusive. All three outcomes are publishable. No threshold is changed after seeing results.

**Primary comparisons (confirmatory):** H1 for the baseline at Type 3 across rates, H2 (SelfClean vs baseline) at the 10 per cent rate, Type 3, and H3 (residual inflation vs detector recall, Type 3). Everything else is labelled exploratory. **[DECIDED 8 Nov; six-test extension confirmed by author 8 Nov]** Multiple-comparison handling: Holm correction across the primary comparisons (H1, H2 and H3, for each of the two datasets: six tests). Intervals are reported unadjusted alongside.

## 7. Leakage checks before any training
Run the protocol section 4 checklist on the reference split. Any pre-existing leakage in the source datasets is itself a confound: pre-existing near-duplicates between reference train and T are removed, with counts logged in the provenance log. **[DECIDED 11 Nov, v0.6]** Rule: a training image is excluded if its 224 px pixel array is identical to, or its 64-bit pHash is at distance 0 from, an image of a different group in T or P (`scripts/check_cross_split_duplicates.py`; list in `registers/cross_split_exclusions.csv`). Result on the fixed split: 4 NIH training images excluded, none in HAM10000. Pairs at pHash distance 2–4 are kept, because 64-bit pHash often collides between different chest X-rays and dermoscopy images. The ID-masked ground truth does not cover leakage the IDs miss, which is stated as a limitation.

## 8. Reporting and deliverables
TRIPOD+AI and CLAIM checklists (check current versions before citing). Model card per classifier family. Dataset licence and commercial-use record. Failure-mode list with detection method (seed for a hazard log). Containerised, reproducible pipeline. Data and code availability statement. Figures and tables are generated from run logs only, with run IDs in captions.

## 9. Known limitations to state
Two modalities and two source datasets. Ground truth depends on ID quality. Injected leakage is a model of leakage, not a census of it. Detector thresholds depend on the calibration set and its leakage-type mix; precision on the calibration mix does not hold within single-type conditions (section 5.3). A pre-freeze dry run evaluated on T (section 5.6). Single architecture per modality. Subgroup labels may be noisy. No clinical validation or deployment claim.

## 10. Open items before freeze (checklist)
- [x] Author decisions 1-5 (8 Nov 2026)
- [x] Verify dataset licences and versions at source and fill the register (8 Nov 2026; ISIC 2019 not used)
- [x] Verify detector versions and code/weight licences (11 Nov 2026; all ImageNet-initialised weights and SelfClean, fastdup are non-commercial: all Paper 3 models are research-only)
- [x] Re-check the novelty claims against full texts (8 Nov 2026; see `docs/related_work.md`; Bär et al. withdrawn)
- [x] Author confirmed v0.3 reframing and Holm over six tests (8 Nov 2026)
- [x] Verified NHS problem statement with source (8 Nov 2026)
- [x] Compute estimate (v0.4 design: about USD 17–32 GPU, see `docs/compute_estimate.md`)
- [x] Timing test and full dry run (10 Nov 2026; `docs/compute_estimate.md`, dry run 10; revised grid about 125–185 GPU h)
- [x] Author decision on threshold transfer: one threshold per detector, per-condition achieved precision, default-threshold sensitivity (10 Nov 2026)
- [x] Record each tool's documented default threshold with source in the detector register (11 Nov 2026: CleanVision 0.9 on our score, fastdup 0.96; SelfClean has none applicable; fastdup similarity = cosine is UNVERIFIED)
- [x] Cross-split duplicate check on both splits; 4 NIH training images excluded (11 Nov 2026; provenance log)
- [x] Power check: pilot-free simulation (11 Nov 2026; `docs/power_check.md`)
- [x] Author decision: 10 seeds for the 13 primary H1/H2 conditions per dataset (11 Nov 2026)
- [x] Author approval of the external label mappings (section 4), 11 Nov 2026
- [x] External caches built and hashed (11 Nov 2026): CheXpert radiologist-labelled frontal validation + test images from the author's CheXlocalize download (720 images, 700 patients); PAD-UFES-20 v1, CC BY 4.0 (2,298 images, 1,373 patients). See provenance log
- [x] Venue: SPIE Journal of Medical Imaging, gold open access (CC BY 4.0, USD 1,675), author decision 11 Nov 2026 (`docs/venue_check.md`). Preprint on arXiv/medRxiv allowed; AI-tool use to be disclosed in Materials and Methods
