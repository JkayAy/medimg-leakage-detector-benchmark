# CLAIM 2024 checklist for manuscript v0.3 (DRAFT, 14 Nov 2026)

Source of item numbers and short titles: Tejani AS et al., CLAIM 2024 Update, Radiol Artif Intell 2024;6(4):e240300 (checklist table read from the eScholarship copy, https://escholarship.org/content/qt9zf6q2rb/qt9zf6q2rb.pdf, 14 Nov 2026). Before submission, transfer to the official checklist file and copy the full item wording from it.

| # | Item (short title) | Where reported / note |
| --- | --- | --- |
| 1 | Identification as a study of AI methodology, specifying the category of technology | Title; Abstract (deep-learning classifiers, detector representations) |
| 2 | Summary of study design, methods, results, and conclusions | Abstract (unstructured, per JIIM) |
| 3 | Scientific and/or clinical background, intended use and role of the AI approach | Sec. 1 |
| 4 | Study aims, objectives, and hypotheses | Sec. 1 (H1–H3); Sec. 2.7 |
| 5 | Prospective or retrospective study | Sec. 2 (retrospective use of public datasets; controlled injection experiment) — make explicit in Sec. 2.1 |
| 6 | Study goal | Sec. 1, Sec. 2.7 |
| 7 | Data sources | Sec. 2.1; Data availability |
| 8 | Inclusion and exclusion criteria | Sec. 2.2 (cross-split exclusions), Sec. 2.6 (eligible labels) |
| 9 | Data preprocessing | Sec. 2.1 (224 × 224 cache), Sec. 2.3 (perturbations) |
| 10 | Selection of data subsets | Sec. 2.2 (T, P, calib-T, calib-P) |
| 11 | De-identification methods | Sec. 2.1 (public de-identified datasets; no further processing) |
| 12 | How missing data were handled | Sec. 2.1 (CheXpert uncertain labels); Sec. 2.10 (missing subgroup values) |
| 13 | Image acquisition protocol | Not applicable beyond dataset descriptions (public retrospective datasets); cite dataset papers |
| 14 | Definition of method(s) used to obtain reference standard | Sec. 2.1 (report-mined NIH labels; HAM10000 diagnoses; CheXpert radiologist labels) |
| 15 | Rationale for choosing the reference standard | Sec. 2.1; patient/lesion identifiers as leakage ground truth (Sec. 2.2) |
| 16 | Source of reference standard annotations | Dataset papers [R-Wang2017; R-Tschandl; R-Irvin; R-Saporta; R-Pacheco] |
| 17 | Annotation of test set | Same as 14–16; no new annotation |
| 18 | Inter- and intrarater variability | Not assessed (public labels); state in Limitations |
| 19 | How data were assigned to partitions | Sec. 2.2 |
| 20 | Level at which partitions are disjoint | Sec. 2.2 (patient / lesion) |
| 21 | Intended sample size | Sec. 2.5 (seeds); docs/power_check.md (pre-registered power check) — add one sentence to Sec. 2.7 |
| 22 | Detailed description of model | Sec. 2.4 (detectors), Sec. 2.5 (classifiers) |
| 23 | Software libraries, frameworks, and packages | Sec. 2.8 (Python, PyTorch); detector register; add versions in supplement |
| 24 | Initialization of model parameters | Sec. 2.5 (ImageNet weights) |
| 25 | Details of training approach | Sec. 2.5 |
| 26 | Method of selecting the final model | Sec. 2.5 (validation macro AUROC; early stopping); linker epoch Sec. 2.4 |
| 27 | Ensembling techniques | Not used |
| 28 | Metrics of model performance | Sec. 2.6 |
| 29 | Statistical measures of significance and uncertainty | Sec. 2.7 |
| 30 | Robustness or sensitivity analysis | Sec. 2.4 (default thresholds), 2.7 (hierarchical bootstrap), 2.1 (label policies); Tables S1–S5 |
| 31 | Methods for explainability or interpretability | Not applicable (not a study outcome) |
| 32 | Evaluation on internal data | Sec. 3 (T) |
| 33 | Testing on external data | Sec. 2.1, 3.7 (CheXpert, PAD-UFES-20) |
| 34 | Clinical trial registration | Not applicable; pre-registration frozen in repository (Sec. 2) |
| 35 | Numbers of patients or examinations included and excluded | Sec. 2.2; Table S1 |
| 36 | Demographic and clinical characteristics of cases in each partition | Not reported — ADD a supplementary table (sex, age band, view/source by partition) from split files before submission |
| 37 | Performance metrics and measures of statistical uncertainty | Sec. 3; Tables 1–2, S1–S12 |
| 38 | Estimates of diagnostic performance and their precision | Table S1 (reference AUROC); diagnostic accuracy not a study outcome |
| 39 | Failure analysis of incorrectly classified cases | Not applicable as such; failure modes of cleaning in Sec. 4 and docs/submission/failure_modes.md |
| 40 | Study limitations | Sec. 4 |
| 41 | Implications for practice, intended use and clinical role | Sec. 4 (Practical meaning); research use only |
| 42 | Reference to the full study protocol | Sec. 2 (pre-registration in repository) |
| 43 | Availability of software, trained model, and/or data | Statements and Declarations |
| 44 | Sources of funding and role of funders | Statements and Declarations |

Open items before submission: item 5 sentence, item 21 sentence, item 23 versions table, item 36 demographics table.
