# Closest prior work (novelty check, 8 Nov 2026)

Status key: VERIFIED = title/authors/venue checked at source by us; FULL TEXT = read in full by the novelty-check pass; ABSTRACT = abstract only (UNVERIFIED beyond the abstract).

| Paper | IDs | Status | Relevance |
| --- | --- | --- | --- |
| Gröger et al., "Intrinsic Self-Supervision for Data Quality Audits", NeurIPS 2024 D&B | arXiv 2305.17048 | FULL TEXT | Detector ranking (AUROC/AP). Table 11 (App. G.2): same-patient AP 7.5 on CheXpert (AUROC 70.5), same-lesion AP 28.4 on HAM10000 (AUROC 98.7), full datasets, SelfClean only. Subsample (2,000 images): AP 1.9 / 30.0; pHash on HAM10000 subsample AUROC 71.3, AP 2.7. Table 3 retrains linear/kNN on frozen features only; no patient-split reference. |
| Gröger et al., "CleanPatrick: A Benchmark for Image Data Cleaning", J. Data-centric ML Research 2026 | arXiv 2505.11034 | FULL TEXT | Ranking-only benchmark (Fitzpatrick17k). pHash near-duplicate AUROC 50.5, AP 31.6 (base rate 21.4%). No retraining. |
| Huang et al., "Near-duplicate contamination inflates brain MRI benchmark performance: a size-matched, multi-seed MedNeXt-B study", Front Med 2026;13:1955863 | doi:10.3389/fmed.2026.1955863; PMC13690018 | VERIFIED | pHash screen recovers 5.8% of known same-patient slice pairs (precision 81.6%); contaminated vs screened accuracy +0.0261. Names residual leakage as a limitation; does not quantify it against a patient-level reference. |
| Vangala et al., "Scores That Hold, Benchmarks That Leak: Measuring Dataset Contamination in Public Brain-Tumor MRI Classification" | arXiv 2610.00421 | VERIFIED | Three-layer contamination audit; removing leaked test images leaves scores almost unchanged. Implies a possible null at duplicate level. |
| Vasinkova, Jochymek, Gajdos, "Quantifying performance inflation from hidden sample dependence...", bioRxiv 2026 | doi:10.64898/2026.10.01.755883 | FULL TEXT (via agent); landing page blocked to us: check manually | Graded dose-response of inflation (blood-cell images), no cleaning step. |
| Nguyen, J Imaging Inform Med 2026 | doi:10.1007/s10278-026-02403-2 | ABSTRACT | Dedup on/off x patient/random split; AUC inflated 1.7 pp on one probe task. |
| Uçar, J Imaging Inform Med 2026 | doi:10.1007/s10278-026-02430-z | ABSTRACT | pHash groups vs patient IDs; pHash fragments patients more than it merges them. |
| Packhäuser et al., Sci Rep 2022;12:14851 | PMC9434540; arXiv 2103.08562 | FULL TEXT (passages) | Siamese patient verification on ChestX-ray14; privacy framing, no classifier leakage experiment. Basis for our linker. |
| Gaspar Alves et al., "Few-Shot Fingerprinting Subject Re-Identification in 3D-MRI and 2D-X-Ray" | arXiv 2512.16685 | FULL TEXT | Retrieval only. Check citation surname ("Gaspar" in running head). |
| Tampu et al., Sci Data 2022 | doi:10.1038/s41597-022-01618-6 | ABSTRACT | OCT leakage inflation. |
| Barz & Denzler, J Imaging 2020 (ciFAIR) | - | ABSTRACT | CIFAR test duplicates. |

Withdrawn: "Bär et al." (cited in an earlier session) could not be traced to any source. Do not cite.
Withdrawn: "pHash recovers 3.3% of HAM10000 same-lesion groups" — no source found. Do not use.
