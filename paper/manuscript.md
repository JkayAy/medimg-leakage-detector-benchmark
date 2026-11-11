---
title: "How much leakage inflation survives automated cleaning? Residual inflation versus retained same-patient leakage across detector representations in medical image classifiers"
author: "Ayodele Kolawole"
status: "DRAFT v0.1, 11 Nov 2026. Target: Journal of Imaging Informatics in Medicine (fallback SPIE JMI); convert to British English and the Springer layout (150-250-word unstructured abstract, 4-6 keywords, Statements and Declarations before references) at typesetting. Every number marked [RESULT: ...] comes from the frozen analysis of logged grid runs and is filled in only after tiers 0-2 are complete. Pre-registration: docs/prereg/prereg_v0.8.md (frozen 11 Nov 2026)."
---

<!-- Drafting rules: no result without a logged run (placeholders below); references only from paper/references.md
(verified); no "novel"/"first"; associational language; research use only; American spelling. -->

# Abstract

**Purpose:** Automated duplicate and leakage detectors are widely used to clean medical imaging datasets before model evaluation. We quantified how much test-set performance inflation from patient-level leakage remains after such cleaning, and how the remaining inflation relates to the share of leaked images a detector removes.

**Approach:** In NIH ChestX-ray14 and HAM10000 we injected controlled leakage (exact copies, perturbed copies, and different images of test patients or lesions) into the training sets at 1% to 25% of the test-set size, replacing training images so that training-set size stayed constant. Six detector representations (hash, perceptual hash with ImageNet features, SelfClean, fastdup, CleanVision and a siamese patient linker) were applied at calibrated thresholds and at fixed removal budgets, with random removal, label-error ranking (Cleanlab), size-matched and composition-matched controls. Fixed DenseNet-121 and ResNet-50 classifiers were retrained and evaluated against a patient-level reference on a fixed test set and on CheXpert and PAD-UFES-20. The analysis was pre-registered.

**Results:** [RESULT: residual inflation after hash cleaning at 10% and 25%, NIH and HAM10000, with 95% CI; H1 Holm-adjusted p; run ids]. [RESULT: SelfClean versus hash at equal budget, H2]. [RESULT: slope of residual inflation on retained leakage within rate and budget strata, H3]. [RESULT: external AUROC change, H5].

**Conclusions:** [To be written from the confirmatory results only; no claim beyond the pre-registered tests.]

**Keywords:** data leakage; deduplication; near-duplicate detection; chest radiography; dermoscopy; evaluation methodology

<!-- 250-word limit: check after results are inserted. -->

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

**External sets.** For chest radiographs we used the radiologist-labeled frontal validation and test images of CheXpert [R-Irvin; R-Saporta] (720 images, 700 patients), evaluated on the seven findings shared with NIH ChestX-ray14 (atelectasis, cardiomegaly, consolidation, edema, pleural effusion, pneumonia, pneumothorax). Uncertain labels were ignored for that label (primary) and set to negative or positive in sensitivity analyses. For skin we used PAD-UFES-20 [R-Pacheco] (2,298 smartphone clinical images, 1,373 patients), mapping actinic keratosis to akiec, basal cell carcinoma to bcc, melanoma to mel, nevus to nv and seborrheic keratosis to bkl. Squamous cell carcinoma has no HAM10000 class and was excluded (primary) or mapped to akiec (sensitivity). PAD-UFES-20 is a different modality from dermoscopy; it was used to check whether test-set inflation is accompanied by any change on unseen data, not to estimate generalization.

All datasets are public and de-identified and were used under their published terms (Sec. 7). Images were resized to 224 × 224 pixels once and cached; the cache manifests are hashed.

## 2.2 Reference split, test set and pool

Each dataset was split by group (patient or lesion), with a fixed seed, into training (60% of groups), validation (10%), calibration (10%) and test (20%) partitions. Within the test groups, a fixed subset of images forms the test set T, and the remaining images of multi-image groups (half of each group's images, rounded down) form a pool P that is never part of the reference training set. The calibration partition is split the same way (calib-T, calib-P). On the fixed split, T has 12,768 NIH images (6,162 patients) and 1,606 HAM10000 images (1,494 lesions); P has 8,195 and 400 images. [RESULT: final role counts after exclusions, split_counts.json of the grid].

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

All code is our own (Python, PyTorch). Each run logged its configuration, seed, code commit, library lock-file hash, data manifest hash, split hash, hardware and metrics, under a unique run identifier; figures and tables were generated from the run logs only and cite their run identifiers. Runs were executed on rented cloud graphics processing units (GPUs) through a shared, lock-protected task queue. [RESULT: GPU types and total GPU hours, compute log].

## 2.9 Pre-freeze runs (disclosure)

Before freezing, one dry run (one seed, Type 3 at 10%, HAM10000 with all detectors and NIH with three) and two code smoke tests (random-weight models) were run end to end. They were used to check the pipeline and to measure run time. Their detector-side counts showed that calibrated thresholds remove few Type 3 images, which motivated the operating-curve arm and the equal-budget form of H2; no classifier result on T was used for any design decision. These runs are marked not reportable in the run log and excluded from all results.

## 2.10 Use of AI tools

The author used Claude (Anthropic), a large language model-based assistant, under the author's direction and review for literature search support, writing and testing experiment and analysis code, managing cloud compute runs, independent design reviews of the pre-registration, and drafting and editing text. All design decisions were made by the author and recorded in the pre-registration before the main experiments; all numerical results come from logged runs; every reference was checked against its source. The author takes full responsibility for the content.

# 3 Results

<!-- Every number below is a placeholder until the frozen analysis has run (analysis/out/<dataset>/results.json). -->

## 3.1 Runs and reference performance

[RESULT: runs completed, failed and reused per dataset; run id range]. Reference macro AUROC on T was [RESULT: NIH reference AUROC, 95% CI, run ids] for NIH ChestX-ray14 and [RESULT: HAM reference AUROC] for HAM10000.

## 3.2 Uncleaned inflation and exposure

[RESULT: Table 1, uncleaned inflation by type and rate with exposure fraction; null-result branch per type]. [RESULT: exposed-subset inflation].

## 3.3 Detector performance on leaked images

[RESULT: Table 2, precision, recall, AP, flagged and clean images removed at calibrated thresholds, per detector, type and rate]. [RESULT: Jaccard overlap of flagged sets]. [RESULT: linker validation verification AUROC].

## 3.4 Residual inflation after cleaning (H1)

[RESULT: residual inflation after hash cleaning at 10% and 25%, both datasets, 95% CI, p, Holm-adjusted p, delta class]. [RESULT: size-adjusted and composition-adjusted residuals]. [RESULT: 1% and 5%, descriptive].

## 3.5 Learned embedding versus hash at equal budget (H2)

[RESULT: D, 95% CI, p, Holm; recalls of both arms]. [RESULT: calibrated-threshold comparison, descriptive].

## 3.6 Residual inflation versus retained leakage (H3)

[RESULT: Figure 2 operating curve; identifiability check; slope b with 95% CI, p, Holm; pooled-model sensitivity]. [RESULT: H3b recall versus AP].

## 3.7 Controls, external sets, calibration and subgroups

[RESULT: rate-0 equivalence per detector; Cleanlab versus random; donor versus reference; unexposed subset]. [RESULT: H5 external differences, CheXpert and PAD-UFES-20]. [RESULT: calibration differences]. [RESULT: subgroup residuals, flagged where unreliable].

# 4 Discussion

<!-- Written after the results. Planned structure, kept free of claims until then:
1. Principal finding in one paragraph, in associational language, with the H1-H3 decisions as tested.
2. Relation to prior work: consistency with low same-patient recall reported for SelfClean [R-Groger2024] and hash screens [R-Huang];
   what the residual-versus-retained-leakage relation adds; Nguyen [R-Nguyen] as the closest pipeline study.
3. Practical meaning for evaluators and curators (NHS context, Sec. 1): what a "deduplicated" claim does and does not
   guarantee; patient identifiers remain the reference; local validation on the deploying site's own data is required.
4. Failure modes and how each would be detected (seed for a hazard log): residual same-patient leakage; detector
   thresholds transferred across leakage mixes; cleaning that removes clean images; composition shift from cleaning.
5. Limitations (from the pre-registration): two datasets and modalities; injected leakage is a model of real leakage;
   ground truth depends on identifier quality and misses leakage the identifiers miss; one fixed architecture and recipe
   per modality; detectors compared as representations under a common scoring rule, not run end to end; SelfClean fitted
   on all images; GPU non-determinism of detector embeddings; HAM10000 25% realized at 24.9%; budgets tied to the injected
   count, which a user does not know; PAD-UFES-20 is a different modality; small external sets; subgroup labels noisy.
6. Research use only: no model here is diagnostic or clinically validated. -->

# 5 Conclusion

[To be written from the confirmatory results only.]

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
