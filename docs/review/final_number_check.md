# Final number check: Paper 3 manuscript (pre-submission)

Checked 14 Nov 2026. Independent verification; no other file was edited.

Files read: `paper/manuscript.md`, `analysis/out/final/tables.md` (S1–S12 and section M), `analysis/out/final/demographics.md` (S13), `analysis/out/final/{ham,nih}/results.json`, `analysis/out/final/runs.csv`, `analysis/out/final/{ham,nih}/split_counts.json`, `docs/review/hostile_review_4_recheck.md`, `analysis/make_tables.py` (retained-fraction code only), `paper/references.md` (status column only), `registers/dataset_register.csv` and `registers/provenance_log.md` (external-set counts only), `docs/compute_estimate.md` (run-time line only).

Method: every number in the Abstract, Methods, Results, Tables 1–2, Discussion, Conclusion and Statements was compared with section M or the S tables. Independently of `make_tables.py`, I re-derived every value in Table 1, Table 2 and the Results text from the raw floats in `results.json` (and the exposure fractions and reference AUROCs from `runs.csv`), rounding once, half away from zero, at the printed precision. Values at a rounding boundary were checked against the full float (for example HAM10000 SelfClean recall at 25% = 0.004999999…, which gives 0.00; HAM10000 linker recall at 1 × k at 25% = 0.3075, which gives 0.31).

## Verdict

- **Number mismatches: 0.** Every number in the manuscript equals the logged value rounded once at the printed precision. All 11 double-rounding errors from review 4 are corrected.
- **Must-fix items from review 4:** all fixed except the back-matter placeholders (item 6).
- **Blocking issues: 3** (section 4). One is a Discussion sentence that Table 2 contradicts, one is the open placeholders, and one is the abstract length. All are text edits; no new run is needed.

---

## 1. Number check (task 1)

### 1a. Mismatches

None.

### 1b. What was verified (all match)

| Section | Items checked |
| --- | --- |
| Abstract | H1 at 3 dp (0.006, 0.002 to 0.010; 0.013, 0.007 to 0.018), Holm p 0.014, recall maxima 0.11 / 0.32, exposed range "about 0.04 to 0.06" (logged 0.038–0.061), NIH bound 0.004 (max upper 0.0035) |
| 2.1–2.3 | Partition counts (S1 and `split_counts.json`; images sum to 10,015 and 112,120; groups sum to 7,470 and 30,805; training groups 60.0% on both), 4 excluded, 400 pool images, realised rate 24.9%, 12/12 thresholds at precision 0.9 (S2) |
| 2.5–2.7 | 127 conditions (126 cells plus reference; 127 distinct conditions in `runs.csv`), 760 tasks, 48 H3 cells, realised exposures 1.1/5.3/1.9/8.2% |
| 2.8 | 121.5 h = 10.7 + 110.8 h (`docs/compute_estimate.md`, as cited) |
| 3.1 | 760/760 runs, 115/113 reused, reference AUROC with ranges (re-derived from `runs.csv`), all-label AUROC, external AUROC, CheXpert U-policies identical, linker 0.9985/0.9981 (epoch 10), S13 shares (44% vs 34% AP; vidir_molemax 0.0 in P) |
| 3.2 + Table 1 | All 40 numeric cells and the in-text repeats; exposures re-derived from `runs.csv`; exposed subset (0.050, 0.038, 0.039; classes bkl/mel/nv from the corrected S7 index key); NIH exposed range −0.001 to 0.002 (logged −0.00094 to 0.00209) |
| 3.3 + Table 2 | All 48 cells; Type 1/2 recall; 1 × k maxima at 10% and 25% (0.18/0.31; 0.06/0.09; linker 0.45/0.55); AP maxima (0.16/0.04/0.46; 0.29/0.08/0.58); 59.5/52.9/0.11; 108/97/0.10; fastdup default about 8,400 (8,371.6), precision 0.03; Jaccard ≤ 0.20 for non-hash-type pairs (max 0.196) and 1.00 for NIH hash-type pairs |
| 3.4 | H1 at 4 dp, 0.00999, IUT p 0.002, Holm 0.014; retained fraction 1.50/0.99 and denominator 0.004; NIH H1, p 0.598, Holm 1.0; descriptive 0.000/0.004; size-adjusted, composition-adjusted (4 values), exposed residuals after cleaning |
| 3.5 | H2 estimates, p values, Holm 0.76/1.0, recalls 0.041/0.064 and 0.041/0.020, calibrated-threshold difference −0.001/0.000 |
| 3.6 | Recall spread 0.13–0.33 and 0.33–0.58; slopes, p values, Holm 0.20/0.76; hierarchical interval 0.007 to 0.101; pooled slopes; H3b |
| 3.7 | 12 rate-0 tests, 24 unexposed cells, Cleanlab-vs-random equivalence pattern, Cleanlab and random arms against the reference (all six quoted values), HAM10000 25% comparison, H5 bounds 0.020/0.015, ECE and Brier values (4 dp) |
| Discussion/Limitations | 0.11 hash precision, about 12% (8,371.6 / 68,664 = 12.2%), 0.015, 1,606, epoch 10 of 10, 720 images and five findings |
| Statements | Licence terms match `registers/dataset_register.csv` |

**Values not in `tables.md` but traceable elsewhere** (acceptable, listed for completeness): run hours (`docs/compute_estimate.md`, cited in the text); CheXpert 720 images / 700 patients, pneumonia 19 and pneumothorax 16 positives, and PAD-UFES-20 2,298 images / 1,373 patients (`registers/provenance_log.md`, `registers/dataset_register.csv`); S13 shares (`demographics.md`). The PAD-UFES-20 "less than 0.003" claim is true of the seed mean (0.0021). One seed differs by 0.0033. Consider writing "the mean by 0.002".

---

## 2. Status of the review 4 must-fix list (task 2)

| Item | Status | Evidence |
| --- | --- | --- |
| N1 (HAM 1 × k recall "at 10%") | Fixed | Line 146: "0.18 at 10% and 0.31 at 25% (linker)" |
| N2 (NIH 1 × k "at 10%") | Fixed | "at most 0.06 at 10% and 0.09 at 25% at 1 × k" |
| N3 (AP depends on rate) | Fixed | "AP does not depend on the threshold but rises with the leakage rate", with maxima at both rates |
| N4 (Jaccard) | Fixed | "at most 0.20 for any pair that is not both hash-type … Jaccard 1.00" on NIH; matches S11 |
| N5 (retained fraction) | Fixed | 0.99 and 1.50, with a note on instability |
| N6 (Cleanlab at 25%) | Fixed | "at 25% on NIH at 0.5 × k and 1 × k, but not at 25% on HAM10000 (any budget) or on NIH at 2 × k" |
| N7 (partition counts in S1) | Fixed | S1 now has Validation, Calib-T and Calib-P columns |
| N8 (Brier sign/precision) | Fixed | "−0.0022 (−0.0041 to −0.0004)" |
| Double rounding (11 values) | Fixed | All 11 now equal the once-rounded logged value (Table 1: 0.013, 0.017, −0.002, 0.000; text: 0.038 ×2, 0.008, 0.002, −0.007; Table 2: 0.45, 0.02, 0.00). Section M of `tables.md` now supplies values at manuscript precision |
| Exact-copy wording | Fixed | Abstract: "The two detectors run on exact copies (hash baseline and SelfClean) found all of them". Discussion line 183 and the Conclusion name hashing and SelfClean |
| H3 hierarchical interval | Fixed | Line 171 reports 0.007 to 0.101, notes that it excludes zero and states that the confirmatory decision rests on the primary interval |
| Retained-fraction cut-off | Fixed (removed rather than disclosed) | `make_tables.py` line 267 now computes the ratio for every cell with a non-zero denominator; the S5 note and Sec. 2.10(iii) say "every cell" and flag instability |
| Calibration claim | Fixed | Line 179 now gives the 25% Brier changes with CIs ("small decreases"). Every ECE interval in S9 includes zero, so "ECE changed little" holds |
| Sec. 2.10(ii) completeness | Largely fixed | Now lists exposure fractions, partition counts and Table S12. Not listed: Table S13, which is transcribed from a pandas run on the cache index (see 3b, item 4) |
| S7 header | Fixed | "Labels used (index into the full label list)", with an explicit index-to-class key |
| Linker epoch | Fixed | Limitations: "its best epoch was the last allowed (10 of 10), so it may be under-trained" |
| Placeholders (review 4, must-fix 6) | **Not fixed** | Line 209 "[Author to confirm against JIIM policy.]"; line 215 "[public repository URL and archived DOI, to be added before submission]"; line 221 "[Author to complete.]". (The `references.md` DETAILS entries are cleared: none remain. All 25 citation keys match.) |

Review 4 "should-fix" items still open: section 3 item 10 (line 193(ii), see 3a), item 4 (subgroup sentence, see 3b), and the O4 leftovers (S10 reliability flag; resamples used for non-confirmatory estimates). None of these blocks submission.

---

## 3. Unsupported statements, overclaims and language (task 3)

### 3a. Statements not supported by the tables

1. **Line 183 (Discussion, first paragraph). Contradicted by Table 2.** "the six detector representations remove only a small share of the different images of the same patient or lesion (at most about a third, by a purpose-trained linker on chest radiographs)". This is true only at calibrated thresholds. Table 2 itself shows the NIH linker at 1 × k = 0.45, and S6n gives 0.55 (25%, 1 × k) and 0.68 (25%, 2 × k). **Fix:** "(at their calibrated thresholds, at most about a third, …; at a removal budget equal to the number of leaked images the linker found about half)".
2. **Conclusion, line 201.** "the six detector representations removed few different images of the same patient or lesion" has the same problem in a softer form. **Fix:** add "at their calibrated thresholds", or write "removed a minority".
3. **Line 193(ii).** "our thresholds … kept little of their precision on same-patient leakage". This overgeneralises: the NIH linker kept 0.71 (10%) and 0.87 (25%) against 0.90 at calibration, and the NIH hash-type detectors flagged under one image at precision 1.0 (S5n). Review 4 item 10, not fixed. **Fix:** restrict to "the hash threshold on HAM10000 and the SelfClean threshold on NIH (precision 0.11 and 0.10)", as line 146 already does.
4. **Line 62, Table 2 caption, and Abstract ("each tool's features scored by a common similarity rule").** The common rule is described as "maximum cosine similarity to T". The hash baseline (1 − Hamming/64), CleanVision (fixed 1.0/0.9) and the hash part of pHash + ImageNet are not cosine similarities, as the bullet list just below line 62 says. This is internally inconsistent. **Fix:** "maximum similarity to any image of T (cosine similarity for the learned representations; hash and CleanVision scores as defined below)".
5. **Line 121.** "Sex, age and image source or view were similarly distributed across the training, validation, calibration and test partitions (Table S13)". Calib-P differs as much as P does (HAM10000 vidir_molemax 0.005; NIH AP 0.45), and training differs from T by about 7–10 points (HAM10000 vidir_molemax 0.393 vs 0.496 and vidir_modern 0.332 vs 0.263; NIH AP 0.404 vs 0.338). **Fix:** "were broadly similar across the training, validation, calib-T and T partitions (differences up to about 10 percentage points in image source and view); the pools P and calib-P differed …".

### 3b. Minor (not blocking)

1. Line 179 / S10: the text says subgroups need "at least 20 positive and 20 negative images", but the S10 headers say "labels with ≥ 20 positives". Align the header (the S12 note already uses the text's rule).
2. S10h shows "inflation survives" for HAM10000 image sources rosendahl and vidir_modern at 25% (uncleaned and cleaned), and the text does not mention this (review 4 item 4). A one-line descriptive mention would pre-empt a reviewer.
3. Table 1, NIH Type 2 at 10%, lower bound "0.000" (logged −0.0003). This is correct under the rounding rule. Printing "−0.000" would show the interval is not one-sided (cosmetic).
4. Line 30 says "Supplementary Tables S1–S12 are generated by script", but Table S13 is cited (line 121) and comes from a separate pandas run transcribed into `demographics.md`. State its provenance in line 30 or Sec. 2.10(ii).
5. Front-matter status line (line 4) and comment at line 117: "Every number comes from analysis/out/final/tables.md" is not strictly true (S13, run hours and external-set counts come from other files). This is harmless if the front matter is stripped at submission.
6. References (from `references.md` status notes, not new findings): R-NHSADF date unconfirmed and content verified only via a search excerpt; the R-Bussola "up to 41%" figure was read from the arXiv version, while the entry lists the published LNCS version too; R-Nguyen was checked from the abstract only. Resolve these before typesetting.

### 3c. British English

No slips found. Checked -ise/-yse spellings, labelled, oedema, naevus, seborrhoeic, recognise, generalisation. "Center" (NIH Clinical Center) and "Apache License" are proper nouns. "Which in real data is unknown" (line 187) is correct ("which" is the subject).

---

## 4. Blocking issues

1. **Placeholders remain** (lines 209, 215, 221): ethics confirmation, code repository URL and archived DOI, acknowledgements. Review 4 must-fix 6 is not done. The Code availability statement cannot go out with a placeholder.
2. **Line 183 contradicts Table 2** ("at most about a third"; Table 2 shows 0.45 for the NIH linker at 1 × k). The Conclusion's "removed few" needs the same qualifier. One-phrase fix (3a items 1–2).
3. **Abstract length.** The comment says 240 words, but the current abstract is 253 whitespace-delimited tokens containing a letter or digit (236 tokens containing a letter; 254 raw tokens including "="). A word processor will count about 253–254, which exceeds the 150–250 limit stated in the manuscript comment. Trim about 5–10 words and update the comment. (I did not re-verify the JIIM limit itself.)

Recommended but not blocking: 3a items 3–5 and 3b items 1–4.
