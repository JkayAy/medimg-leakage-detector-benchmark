---
title: "How much leakage inflation survives automated cleaning? Residual inflation versus retained same-patient leakage across detector representations in medical image classifiers"
author: "Ayodele Kolawole"
status: "DRAFT v0.2, 14 Nov 2026 (results from the frozen analysis inserted). Target: Journal of Imaging Informatics in Medicine (fallback SPIE JMI); convert to British English and the Springer layout (150-250-word unstructured abstract, 4-6 keywords, Statements and Declarations before references) at typesetting. Every number marked [RESULT: ...] comes from the frozen analysis of logged grid runs and is filled in only after tiers 0-2 are complete. Pre-registration: docs/prereg/prereg_v0.8.md (frozen 11 Nov 2026)."
---

<!-- Drafting rules: no result without a logged run (placeholders below); references only from paper/references.md
(verified); no "novel"/"first"; associational language; research use only; American spelling. -->

# Abstract

Automated duplicate detectors are often used to clean medical imaging datasets before evaluation, but how much patient-level leakage inflation they leave behind has not, to our knowledge, been measured. In NIH ChestX-ray14 and HAM10000 we replaced training images with exact copies, perturbed copies or different images of test patients or lesions at 1% to 25% of the test-set size, cleaned the training sets with six detector representations at calibrated thresholds and fixed removal budgets, and compared retrained classifiers with a patient-level reference in a pre-registered design (5 to 10 seeds per condition). Exact copies were always found and removed. Different images of the same lesion or patient were rarely found: recall at calibrated thresholds was at most 0.11 on HAM10000 and 0.32 (siamese linker) on NIH ChestX-ray14. After hash-based cleaning, HAM10000 macro AUROC remained inflated by 0.006 (95% CI 0.002 to 0.010) at 10% and 0.013 (0.007 to 0.018) at 25% leakage (Holm-adjusted p = 0.014); on the leaked lesions themselves, inflation was about 0.04 to 0.06 with or without cleaning. On NIH ChestX-ray14, same-patient leakage did not inflate AUROC even uncleaned. A learned-embedding detector did not leave less inflation than hashing at equal budget, and residual inflation was not significantly related to retained leakage. A label-error negative control was not equivalent to random removal at 25%. Common detectors should not be relied on to remove same-patient leakage; patient identifiers remain the reference, and whether residual leakage matters depends on the dataset.

<!-- Unstructured abstract for JIIM: 242 words. -->

**Keywords:** data leakage; deduplication; near-duplicate detection; chest radiography; dermoscopy; evaluation methodology


# 1 Introduction

Performance figures for medical imaging artificial intelligence (AI) are only as trustworthy as the separation between the data used to train a model and the data used to test it. When images of the same patient appear on both sides of that split, a classifier can recognize the patient rather than the finding, and its measured performance is inflated. This has been shown repeatedly: slice-level rather than subject-level splitting inflated brain magnetic resonance imaging (MRI) classification accuracy by 29% to 55% [R-Yagis], tile-level splitting inflated digital pathology scores by up to 41% [R-Bussola], and random rather than patient-level splitting inflated tuberculosis detection from chest radiographs [R-Nguyen]. Public collections also contain duplicates within and across their own training and test partitions [R-Cassidy].

When patient identifiers are missing or unreliable, the usual safeguard is automated cleaning: exact hashing, perceptual hashing, or similarity in a learned embedding, often through open-source tools [R-Groger2024; R-Truong]. Such tools are evaluated mainly by how well they rank duplicate pairs. Same-patient pairs that are not near-identical are hard: SelfClean reached an average precision of 7.5 on same-patient pairs in CheXpert [R-Groger2024], and a perceptual-hash screen recovered 5.8% of known same-patient brain MRI slice pairs [R-Huang]. What has not been measured, to our knowledge, is the quantity an evaluator actually needs: how much of the performance inflation survives after a detector has been applied, and how that residual relates to what the detector removed. We found no study that compares several detector representations by the inflation they leave behind against a verified patient-level reference, across two imaging modalities, with the training-set size held fixed.

This matters for health services that select and evaluate imaging AI. In England, NHS England's AI Diagnostic Fund supports the deployment of AI tools for chest radiograph analysis across imaging networks [R-NHSADF], and the National Institute for Health and Care Excellence (NICE) early value assessment of AI-derived chest radiograph software relies on evidence generated during use [R-NICE-HTE12]. Evaluators of such tools, and teams curating local validation sets, need to know how far a "deduplicated" result can be trusted.

We therefore ask: given a detector's recall on real same-patient or same-lesion links, how much classifier inflation remains after automated cleaning, relative to a split by verified identifier? We test three pre-registered hypotheses on two datasets: that inflation survives hash-based cleaning (H1), that a learned-embedding detector leaves less inflation than the hash baseline at the same removal budget (H2), and that residual inflation decreases as more of the leaked images are removed, at equal training-set size and leakage rate (H3).

# 2 Materials and Methods

The study design, hypotheses, decision rules and analysis code were pre-registered and frozen on November 11, 2026, before any grid run (pre-registration v0.8 with SHA-256 fingerprints of the protocol, analysis code and pipeline code; Section 7). One earlier engineering dry run and two smoke tests were run before freezing; they are disclosed in Sec. 2.9 and none of their numbers is used. Reporting follows the Checklist for Artificial Intelligence in Medical Imaging (CLAIM 2024) [R-CLAIM] and, where applicable, TRIPOD+AI [R-TRIPODAI].

## 2.1 Datasets

**NIH ChestX-ray14** [R-Wang2017] contains 112,120 frontal chest radiographs of 30,805 patients with 14 finding labels mined from radiology reports. Patient identifiers define ground-truth groups.

**HAM10000** [R-Tschandl] contains 10,015 dermoscopic images of 7,470 pigmented skin lesions in seven diagnostic classes, contributed by four image sources. Lesion identifiers define ground-truth groups.

**External sets.** For chest radiographs we used the radiologist-labeled frontal validation and test images of CheXpert [R-Irvin; R-Saporta] (720 images, 700 patients), evaluated on the seven findings shared with NIH ChestX-ray14 (atelectasis, cardiomegaly, consolidation, edema, pleural effusion, pneumonia, pneumothorax); the external macro AUROC uses those with at least 20 positive and 20 negative images, fixed from the external labels. Uncertain labels were ignored for that label (primary) and set to negative or positive in sensitivity analyses. For skin we used PAD-UFES-20 [R-Pacheco] (2,298 smartphone clinical images, 1,373 patients), mapping actinic keratosis to akiec, basal cell carcinoma to bcc, melanoma to mel, nevus to nv and seborrheic keratosis to bkl. Squamous cell carcinoma has no HAM10000 class and was excluded (primary) or mapped to akiec (sensitivity). PAD-UFES-20 is a different modality from dermoscopy; it was used to check whether test-set inflation is accompanied by any change on unseen data, not to estimate generalization.

All datasets are public and de-identified and were used under their published terms (Sec. 7). Images were resized to 224 × 224 pixels once and cached; the cache manifests are hashed.

## 2.2 Reference split, test set and pool

Each dataset was split by group (patient or lesion), with a fixed seed, into training (60% of groups), validation (10%), calibration (10%) and test (20%) partitions. Within the test groups, a fixed subset of images forms the test set T, and the remaining images of multi-image groups (half of each group's images, rounded down) form a pool P that is never part of the reference training set. The calibration partition is split the same way (calib-T, calib-P). On the fixed split, T has 12,768 NIH images (6,162 patients) and 1,606 HAM10000 images (1,494 lesions); P has 8,195 and 400 images. After exclusions the reference training sets had 68,664 NIH and 6,004 HAM10000 images, the validation partitions 12,079 and 1,006, calib-T 6,348 and 805, and calib-P 4,062 and 194.

Before any training, every training image was compared with every image of another group in T and P. A training image with an identical 224-pixel array, or a 64-bit perceptual hash at distance 0, was excluded (four NIH images; none in HAM10000), so that pre-existing cross-split duplicates do not confound the reference.

## 2.3 Controlled leakage injection

Leaky training sets replace k randomly chosen reference training images with k leaked images, so every training set has the reference size; k = round(r · |T|) for rates r of 0%, 1%, 5%, 10% and 25%. Three leakage types were injected:

- **Type 1 (exact copy):** images of T.
- **Type 2 (perturbed copy):** images of T after a logged random perturbation (JPEG re-encoding at quality 60–95, downscaling to 75%–100% and back, cropping of up to 8% per side, brightness and contrast factors of 0.85–1.15).
- **Type 3 (same patient or lesion):** images from P, that is, different images of test patients or lesions. This is the case of primary interest.

Draws are nested across rates within a seed, so lower-rate leakage is a subset of higher-rate leakage, and the replaced reference images are nested in the same way. Type 3 cannot exceed |P|: on HAM10000 at 25% all 400 pool images were injected (realized rate 24.9%), and realized rates are used throughout. For every condition we logged the leaked test groups and the exposure fraction (leaked groups over test groups).

**Donor composition control.** Adding test-side images changes the training data as well as leaking identity. In a donor control, the same reference images that Type 3 replaces at 10% and 25% were replaced by the same number of images from the calibration partition, whose patients and lesions share no group with T. The difference Type 3 minus donor isolates patient identity from the change in training-set composition.

## 2.4 Detectors and cleaning

Each detector scores every training image against T; a high score means the image probably belongs to a test patient or lesion. We describe each detector as a representation with a common scoring rule (maximum cosine similarity to T), because two of the tools' native pipelines cannot score a training-to-test set of this size exactly:

- **Hash baseline:** 1.0 for an identical pixel array (SHA-256), otherwise 1 − (minimum perceptual-hash Hamming distance)/64.
- **Perceptual hash with ImageNet features:** the maximum of the hash score and the cosine similarity of ImageNet-pretrained ResNet-50 features [R-He2016] (max-fusion of two scales; one threshold is calibrated on the fused score).
- **SelfClean** [R-Groger2024]: the tool's self-supervised DINO [R-Caron] representation, fitted once per dataset without labels on all images, as the tool is designed to be used on a whole collection. This includes T and P, which can only favor SelfClean in comparisons.
- **fastdup:** the tool's built-in feature model.
- **CleanVision:** 1.0 for an exact duplicate set and 0.9 for a near-duplicate set (identical 8 × 8 perceptual hash), as defined by the tool.
- **Siamese patient linker:** our re-implementation of patient verification [R-Packhauser], a ResNet-18 with a 128-dimensional projection trained with a normalized-temperature cross-entropy loss [R-Chen2020] on pairs of images of the same training-set group only. The epoch with the best same-group verification AUROC on validation-partition pairs was kept.

Tool versions, licenses and weight sources are listed in the detector register (Sec. 7).

**Calibrated threshold.** For each detector and dataset, one threshold was fixed on the calibration partition only, before any grid run: injected leakage of all three types at 10% of calib-T, with the reference training images as negatives; the threshold with the highest recall at precision ≥ 0.9, or the highest-precision threshold, flagged, if 0.9 was not reachable. The same threshold was used in every condition, because a user does not know which kind of leakage their data contain. Precision, recall, average precision (AP), images flagged and clean images removed were recorded for every condition against its injected ground truth. CleanVision and fastdup were also run at their documented default cut-offs (sensitivity analysis).

**Operating curve.** Because calibrated thresholds can remove very few same-patient images, each detector was also run at fixed removal budgets of 0.5, 1 and 2 times k: the highest-scoring training images were removed, with ties broken in a seeded random order. Random removal and Cleanlab [R-Northcutt] (ranking by label-issue score, which has no train–test pairing; negative control) were run at the same budgets. This arm was applied to Type 3 at 10% and 25%.

**Size control.** For the hash baseline and SelfClean at each Type 3 rate, a control model was trained on the reference set minus as many random images as the detector flagged in the matched condition.

## 2.5 Classifiers

One pre-specified architecture per modality was fine-tuned from ImageNet weights with a fixed recipe that was not tuned: DenseNet-121 [R-Huang2017] for NIH ChestX-ray14 (14 sigmoid outputs, binary cross-entropy) and ResNet-50 [R-He2016] for HAM10000 (7-way softmax, cross-entropy); AdamW, learning rate 10⁻⁴, weight decay 10⁻⁴, batch size 64, at most 20 epochs, horizontal flip as the only augmentation, early stopping (patience 3) and checkpoint selection on validation macro AUROC. Nothing was tuned on T. Each model was evaluated on T and on its external set with the same checkpoint.

Seeds: 5 per condition (0–4); 10 (0–9) for the conditions behind H1 and H2, the reference, the uncleaned and size-control conditions at Type 3, and the donor controls. Runs whose training set was byte-identical to an earlier run's (same training-set hash and seed) were reused rather than retrained and are marked as such in the run log. In total the grid comprised 127 conditions and 760 tasks per dataset.

## 2.6 Outcomes

The primary metric is macro AUROC on T over the eligible labels: those with at least 50 positive and 50 negative images in T, fixed from T's labels before any model was evaluated (13 NIH findings, excluding hernia; 5 HAM10000 classes, excluding vascular lesions and dermatofibroma). **Residual inflation** is AUROC(model trained on the cleaned leaky set) minus AUROC(reference model), paired by seed; **uncleaned inflation** uses the leaky set without cleaning. Secondary outcomes were the exposed-subset residual (T restricted to the leaked groups of that rate and seed, with the reference evaluated on the same images), the unexposed-subset residual, the size-adjusted residual (cleaned minus size control), the composition-adjusted residual (Type 3 minus donor), calibration (expected calibration error with 15 bins, Brier score, calibration slope and intercept), subgroup residuals (sex, age band, NIH view position, HAM10000 image source), the Jaccard overlap of flagged sets between detectors, and external AUROC.

## 2.7 Statistical analysis

For each comparison the estimate is the mean over seeds of the seed-paired differences on T. Its standard error combines the seed component (standard deviation of the per-seed differences over √k) and the test-set component (standard deviation of a patient- or lesion-level bootstrap of the seed mean, 2,000 resamples, with the same resampled groups for every run so that all comparisons are paired) in quadrature; 95% confidence intervals (CIs) and one-sided p-values use the t distribution with k − 1 degrees of freedom. A hierarchical percentile bootstrap that also resamples seeds is reported as a sensitivity analysis. Equivalence (negative controls) was tested with two one-sided tests at ±δ [R-Schuirmann], with δ = 0.01 AUROC fixed in advance.

- **H1:** residual inflation after hash-baseline cleaning > 0 for Type 3 at 10% and at 25%, tested as an intersection-union test [R-Berger] (the larger of the two one-sided p-values). The 1% and 5% rates are reported descriptively: at those rates at most about 2% of test groups are exposed, so full-T inflation is too small to resolve.
- **H2:** at a removal budget of 1 × k, SelfClean leaves less residual inflation than the hash baseline for Type 3 at 10% (one-sided paired test, 10 seeds).
- **H3:** in the operating-curve arm (48 cells), residual inflation = a(rate, budget) + b·x, where x = realized rate × (1 − recall) is the retained leakage as a fraction of |T| and a has a separate value for each rate × budget stratum, so b is identified only from differences between detectors at the same rate and number of removed images. H3 holds if b > 0. H3 was declared testable only if detector recall spanned at least 0.10 in at least half of the strata (detector-side ground truth only); otherwise it entered the multiplicity correction with p = 1.

Holm correction [R-Holm] was applied across the six confirmatory tests (H1–H3 on two datasets). Each cell was also classed against δ: "inflation survives" (lower 95% bound > δ), "cleaning works" (upper bound < δ) or inconclusive. External equivalence (H5) and the comparison of recall with AP as predictors of residual inflation (within-rate Spearman correlations) are secondary. No analysis of T was run until all cells needed for the confirmatory tests were complete; the analysis code enforces this.

## 2.8 Implementation and reproducibility

All code is our own (Python, PyTorch). Each run logged its configuration, seed, code commit, library lock-file hash, data manifest hash, split hash, hardware and metrics, under a unique run identifier; figures and tables were generated from the run logs only and cite their run identifiers. Runs were executed on rented cloud graphics processing units (GPUs) through a shared, lock-protected task queue. All grid runs used NVIDIA RTX PRO 4500 Blackwell GPUs, with 121.5 h of logged run time (10.7 h HAM10000, 110.8 h NIH ChestX-ray14), excluding detector embedding and setup.

## 2.9 Pre-freeze runs (disclosure)

Before freezing, one dry run (one seed, Type 3 at 10%, HAM10000 with all detectors and NIH with three) and two code smoke tests (random-weight models) were run end to end. They were used to check the pipeline and to measure run time. Their detector-side counts showed that calibrated thresholds remove few Type 3 images, which motivated the operating-curve arm and the equal-budget form of H2; no classifier result on T was used for any design decision. These runs are marked not reportable in the run log and excluded from all results.

## 2.10 Use of AI tools

The author used Claude (Anthropic), a large language model-based assistant, under the author's direction and review for literature search support, writing and testing experiment and analysis code, managing cloud compute runs, independent design reviews of the pre-registration, and drafting and editing text. All design decisions were made by the author and recorded in the pre-registration before the main experiments; all numerical results come from logged runs; every reference was checked against its source. The author takes full responsibility for the content.

# 3 Results

<!-- Source of every number: analysis/out/final_results.md (frozen analysis, commit 013040d, run on the complete grid; per-cell run identifiers in cells.csv). -->

## 3.1 Runs and reference performance

All 760 planned runs per dataset completed successfully (HAM10000: 115 reused; NIH ChestX-ray14: 113 reused); no run failed or was repeated. The reference models reached a macro AUROC on T of 0.952 (range over 10 seeds 0.948–0.955) on HAM10000 and 0.833 (0.831–0.835) on NIH ChestX-ray14. On the external sets, the same reference models reached 0.808 (0.780–0.823) on CheXpert (five findings; pneumonia and pneumothorax had fewer than 20 positive images and were dropped as pre-specified) and 0.609 (0.588–0.635) on PAD-UFES-20, a different imaging modality. The siamese patient linker reached a verification AUROC of 0.999 on validation-partition pairs on both datasets.

## 3.2 Uncleaned inflation and exposure

Table 1 shows inflation without cleaning. Exact copies of test images inflated macro AUROC on both datasets at 25% (HAM10000 0.011, 95% CI 0.005 to 0.017; NIH 0.015, 0.011 to 0.020). Different images of test lesions (Type 3) inflated HAM10000 by 0.013 (0.008 to 0.018) at 25% and by 0.004 (0.000 to 0.008) at 10%. Different images of test patients did not measurably inflate NIH ChestX-ray14 at any rate (25%: 0.001, −0.001 to 0.004); the pre-registered null-result branch applies to NIH Type 3, whose upper 95% bound stayed below δ at every rate. The donor control, which replaced the same training images with images of unrelated patients or lesions, changed AUROC by −0.003 (−0.007 to 0.002) on HAM10000 and 0.000 (−0.002 to 0.003) on NIH at 25%.

Inflation was concentrated in the leaked groups. On the exposed subset of HAM10000 (test images of lesions with injected images), uncleaned Type 3 inflation was 0.039 (0.011 to 0.067) at 5%, 0.050 (0.027 to 0.072) at 10% and 0.039 (0.025 to 0.052) at 25%; on the unexposed subset it was equivalent to zero in every cell. On NIH the exposed-subset differences lay between −0.001 and 0.002.

**Table 1.** Uncleaned inflation, macro AUROC (leaky − reference), mean over seeds with 95% CI. Type 1 and 2: 5 seeds; Types 3 and 4: 10 seeds.

| Type | Rate | HAM10000 | NIH ChestX-ray14 |
| --- | --- | --- | --- |
| 1 exact copy | 10% | 0.005 (−0.004 to 0.014) | 0.006 (0.002 to 0.011) |
| 1 exact copy | 25% | 0.011 (0.005 to 0.017) | 0.015 (0.011 to 0.020) |
| 2 perturbed copy | 10% | 0.003 (−0.006 to 0.012) | 0.003 (−0.000 to 0.007) |
| 2 perturbed copy | 25% | 0.006 (0.002 to 0.010) | 0.007 (0.004 to 0.011) |
| 3 same lesion/patient | 10% | 0.004 (0.000 to 0.008) | 0.000 (−0.002 to 0.002) |
| 3 same lesion/patient | 25% | 0.013 (0.008 to 0.018) | 0.001 (−0.001 to 0.004) |
| 4 donor control | 10% | 0.002 (−0.002 to 0.006) | −0.001 (−0.003 to 0.002) |
| 4 donor control | 25% | −0.003 (−0.007 to 0.002) | 0.000 (−0.002 to 0.003) |

## 3.3 Detector performance on leaked images

At calibrated thresholds, the hash baseline and SelfClean found every exact copy (recall 1.0 on both datasets). Perturbed copies were found less often (HAM10000: hash about 0.40, SelfClean about 0.01; NIH: hash about 0.05, SelfClean about 0.03). Same-patient and same-lesion images were rarely found (Table 2). On HAM10000 no detector exceeded a recall of 0.11; on NIH only the siamese linker found a substantial share (about 0.32 at every rate), with precision 0.71 at 10%. Detectors flagged largely different images: the mean Jaccard overlap of flagged sets between any two detectors was at most 0.12 for Type 3 at 10%.

**Table 2.** Recall on Type 3 leaked images at the calibrated threshold (mean over seeds), by injection rate 1% / 5% / 10% / 25%.

| Detector | HAM10000 | NIH ChestX-ray14 |
| --- | --- | --- |
| Hash baseline | 0.01 / 0.03 / 0.04 / 0.04 | 0.00 / 0.00 / 0.00 / 0.00 |
| pHash + ImageNet features | 0.00 / 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.00 / 0.00 |
| SelfClean | 0.01 / 0.00 / 0.01 / 0.01 | 0.01 / 0.01 / 0.01 / 0.01 |
| fastdup | 0.10 / 0.11 / 0.10 / 0.09 | 0.04 / 0.03 / 0.03 / 0.02 |
| CleanVision | 0.00 / 0.00 / 0.00 / 0.00 | 0.00 / 0.00 / 0.00 / 0.00 |
| Siamese patient linker | 0.09 / 0.06 / 0.06 / 0.06 | 0.32 / 0.32 / 0.31 / 0.32 |

At Type 3 10%, the calibrated hash threshold on HAM10000 flagged a mean of 59.5 images, of which 52.9 were clean (precision 0.11); SelfClean flagged one image. On NIH, SelfClean flagged 108 images, 97 of them clean (precision 0.10).

## 3.4 Residual inflation after cleaning (H1)

After hash-baseline cleaning, residual inflation on HAM10000 was 0.006 (0.002 to 0.010) at 10% and 0.013 (0.007 to 0.018) at 25% (intersection-union p = 0.002; Holm-adjusted p = 0.014): H1 was supported on HAM10000. The 10% estimate lies below δ (classed "cleaning works"); the 25% estimate is inconclusive against δ. On NIH ChestX-ray14 the residual was −0.000 (−0.002 to 0.002) at 10% and 0.001 (−0.001 to 0.003) at 25% (p = 0.60; Holm p = 1.0): H1 was not supported, consistent with the absence of uncleaned inflation. At 1% and 5% (descriptive) the HAM10000 residuals were −0.000 and 0.004.

The HAM10000 residual was not explained by the smaller number of images that cleaning removed: residual minus a size-matched random-removal control was 0.005 (0.001 to 0.010) at 10% and 0.013 (0.007 to 0.019) at 25%. Against the donor control, the composition-adjusted residual after hash cleaning was 0.004 (0.000 to 0.009) at 10% and 0.015 (0.008 to 0.022) at 25%. On the exposed subset, residual inflation after hash cleaning (0.055 at 10%, 0.039 at 25%) and after SelfClean (0.061, 0.039) was no smaller than without cleaning.

## 3.5 Learned embedding versus hash at equal budget (H2)

At a removal budget of 1 × k for Type 3 at 10%, SelfClean minus hash residual inflation was −0.002 (−0.007 to 0.003; p = 0.19, Holm p = 0.76) on HAM10000 and 0.000 (−0.002 to 0.003; p = 0.62, Holm p = 1.0) on NIH: H2 was not supported on either dataset. The two detectors removed similar, small shares of the leaked images at this budget (recall HAM10000: SelfClean 0.041, hash 0.064; NIH: 0.041 and 0.020).

## 3.6 Residual inflation versus retained leakage (H3)

Recall varied enough across detectors for H3 to be tested on both datasets (recall spread ≥ 0.10 in all six rate × budget strata on both). The slope of residual inflation on retained leakage, within strata, was 0.052 (−0.010 to 0.113; p = 0.039, Holm p = 0.20) on HAM10000 and 0.003 (−0.008 to 0.014; p = 0.23, Holm p = 0.76) on NIH: H3 was not supported on either dataset. A pooled model without stratum effects, reported as a sensitivity analysis because rate and budget confound it, gave 0.029 (0.008 to 0.049) on HAM10000. Recall was not a better predictor of residual inflation than AP (secondary; HAM10000 difference in within-rate Spearman correlations 0.35, 95% CI −0.29 to 0.47; NIH −0.01, −0.12 to 0.14).

## 3.7 Controls, external sets, calibration and subgroups

At 0% leakage every detector's cleaning was equivalent to the reference (all 12 TOSTs). The donor control was equivalent to the reference at 10% and 25%, and residual inflation on the unexposed subset was equivalent to zero in all 24 cells. The label-error negative control behaved as intended at 10% (Cleanlab equivalent to random removal at every budget on both datasets) but not at 25%: Cleanlab left less inflation than random removal on HAM10000 at every budget (for example −0.008, 90% CI −0.015 to −0.002, at 1 × k) and on NIH at 2 × k (−0.012, −0.016 to −0.009).

External AUROC after uncleaned Type 3 leakage was not shown to be equivalent to the reference at any rate on either dataset (90% intervals reaching up to 0.02 from zero, beyond δ); these tests are inconclusive and show no evidence of a change. Calibration changed little: after hash cleaning at Type 3 10%, ECE changed by 0.003 (−0.003 to 0.008) on HAM10000 and 0.000 on NIH, and the Brier score by −0.002 and 0.000. Subgroup residuals (sex, age band, view position, image source) are given in [SUPPLEMENT: subgroup table generated from results.json]; none is interpreted beyond the full-test-set results.

# 4 Discussion

Across two datasets and six detector representations, automated cleaning removed exact copies of test images completely but removed few different images of the same patient or lesion. Where such leakage inflated test performance (HAM10000), the inflation remained after hash-based cleaning, by 0.006 macro AUROC at 10% and 0.013 at 25% leakage of the test-set size, and it was no smaller on the leaked lesions themselves after cleaning with any of the tested detectors. Where it did not inflate test performance (NIH ChestX-ray14), there was nothing for cleaning to remove. The two further hypotheses were not supported: a learned self-supervised embedding did not leave less inflation than hashing at the same removal budget, and the within-stratum relation between retained leakage and residual inflation was not significant after correction for multiple testing.

**Size of the effect.** The supported H1 result is small on the whole test set. At 10% leakage the estimate and its upper bound lie below the pre-specified material threshold of 0.01, and at 25% the estimate exceeds it but the interval does not exclude it. The inflation is diluted on the full test set because only the leaked groups are affected: on the exposed subset of HAM10000 it was about 0.04 to 0.06 AUROC, and on the unexposed subset it was equivalent to zero. The full-test-set figure therefore scales with how many test patients or lesions have leaked images, which in real data is unknown. The exposed-subset result is the more direct measure of how much a model profits from having seen a lesion, and it did not change with cleaning.

**Why the datasets differ.** In HAM10000 the grouping unit is the lesion, so a Type 3 image shows the same lesion as a test image. In NIH ChestX-ray14 the grouping unit is the patient, whose radiographs in the dataset include follow-up studies that can carry different finding labels. A model that has seen one image of a lesion may recognize that lesion and its diagnosis; a model that has seen another radiograph of a patient gains less if the findings differ between studies. This is a hypothesis, not a result. Our design does not identify which of these differences explains the contrast, and we do not claim that same-patient leakage is harmless in chest radiography generally: exact copies did inflate NIH by 0.015 at 25%, and other label structures, tasks or architectures may behave differently. The NIH result is consistent with the observation that patient identity is recoverable from chest radiographs [R-Packhauser] without that identity necessarily helping a classifier predict the finding.

**Relation to prior work.** The low same-patient recall of hash and generic-embedding detectors agrees with the low same-patient average precision reported for SelfClean on CheXpert [R-Groger2024] and the low recovery of same-patient brain MRI slices by a perceptual-hash screen [R-Huang], and with benchmarks of pretrained embeddings for near-duplicate detection [R-Truong]. Studies of splitting errors have reported far larger inflation [R-Yagis; R-Bussola; R-Nguyen], but they compared whole-dataset image-level splits with subject-level splits, in which most test subjects can be exposed; our rates expose a minority of test groups and our estimates should be read per exposed group (Sec. 3.2). The contribution here is the evaluator's quantity, residual inflation after cleaning against a verified patient-level reference at fixed training-set size, rather than pair-ranking accuracy.

**Practical meaning.** A dataset described as "deduplicated" by hashing or by generic embedding similarity can still contain same-patient or same-lesion leakage, and on some datasets that leakage inflates performance on the affected patients. A purpose-trained patient linker found about a third of same-patient chest radiographs, more than any generic tool, but still left most in place. For evaluators of imaging AI, including NHS teams assembling local validation sets (Sec. 1), patient identifiers remain the only reliable safeguard; where identifiers are unavailable, automated cleaning should be reported as a partial measure, and reported performance should be checked on a split that is known to be patient-disjoint. Local validation on the deploying site's own data remains necessary.

**Failure modes and how they would be detected.** (i) Residual same-patient leakage after cleaning: detected only by a patient-level split or a purpose-trained linker, not by generic deduplication. (ii) A detector threshold calibrated on one leakage mix and applied to another: we fixed one threshold for all types, and recall varied widely by type (Sec. 3.3). (iii) Cleaning that removes mostly clean images (hash precision 0.11 on HAM10000 Type 3; SelfClean 0.10 on NIH): detected by inspecting flagged pairs before removal. (iv) Changes in training-set composition caused by cleaning: our size and donor controls did not account for the HAM10000 residual, but in other data they might.

**Negative-control failure.** Cleanlab, which ranks label issues without any train–test pairing and was intended as a negative control, left less inflation than random removal at 25% leakage (HAM10000 at every budget; NIH at the largest). A plausible explanation is that leaked images whose labels disagree with the model's out-of-sample predictions are ranked high, but we did not test this. It means that label-error removal is not inert at high leakage, and differences of similar size between other arms at 25% should be read with caution.

**Limitations.** We studied two datasets and two modalities with one fixed architecture and training recipe per modality, so the results may not transfer to other tasks, label structures or models. Injected leakage is a model of real leakage: images were moved into training at chosen rates, and real collections may contain leakage that patient identifiers miss and that our ground truth therefore cannot count. Detectors were compared as representations under a common scoring rule (maximum cosine similarity to the test set), not run end to end through each tool's native pipeline; SelfClean's representation was fitted on all images, including the test set, which can only favor it. Calibrated thresholds were fixed on injected leakage of all three types, and the removal budgets are tied to the injected count, which a user does not know. On HAM10000, Type 3 at 25% was realized at 24.9% because the pool was exhausted. Detector embeddings computed on GPUs are not bit-for-bit deterministic. The external sets are small (CheXpert, 720 images and five usable findings) or of a different modality (PAD-UFES-20), so the external equivalence tests were inconclusive rather than informative. Subgroup labels are coarse and some subgroups are small. Five of the six confirmatory tests were not supported; the supported test has a small full-test-set effect.

No model in this study is a diagnostic device or clinically validated; all models and results are research evidence only.

# 5 Conclusion

Common automated duplicate detectors removed exact copies of test images but few different images of the same patient or lesion. On HAM10000, test-set inflation from same-lesion leakage survived hash-based cleaning and was concentrated in the leaked lesions; on NIH ChestX-ray14, same-patient leakage did not inflate performance. Automated cleaning should not be presented as equivalent to a patient-level split, and whether residual leakage matters should be checked on each dataset.

# Disclosures

The author declares no conflicts of interest. This work received no specific funding.

# Code, Data, and Materials Availability

All code needed to reproduce the experiments (split generation, leakage injection, detector scoring, training, evaluation, analysis, figure generation, run logs and the frozen pre-registration) is available at [public repository URL and archived DOI] under the Apache License 2.0. NIH ChestX-ray14 is available from the NIH Clinical Center; HAM10000 from Harvard Dataverse (https://doi.org/10.7910/DVN/DBW86T); PAD-UFES-20 from Mendeley Data (https://doi.org/10.17632/zr7vgbcyr2.1); and CheXpert validation and test images and labels from Stanford AIMI under its research use agreement. No CheXpert images, derived images or split lists are shared; the code regenerates them from the original files. Trained models are not released; all derive from ImageNet-pretrained weights under non-commercial research terms and are for research use only.

# Acknowledgments

[Author to complete.] The author acknowledges the NIH Clinical Center for providing the ChestX-ray14 dataset.

# References

See `paper/references.md` (numbered in citation order at typesetting; every entry verified at source before submission).

# Biography

Ayodele Kolawole is an independent artificial intelligence engineer and researcher in the United Kingdom. He received his MSc degree in artificial intelligence with distinction from Teesside University and his BSc degree in computer science from the University of Ilorin. His research interests include evaluation methodology for medical imaging AI, data leakage and curation, and explainable AI for chest radiography.
