# Hostile review 4 (re-check): Paper 3 manuscript v0.3

Reviewer role: independent, sceptical reviewer for the Journal of Imaging Informatics in Medicine (JIIM). Reviewed 14 Nov 2026.
Files read: `paper/manuscript.md` (v0.3), `analysis/out/final/tables.md`, `analysis/make_tables.py`, `docs/review/hostile_review_3_final.md`, `docs/prereg/prereg_v0.8.md`, `docs/prereg/deviations_log.md`, `docs/prereg/FROZEN.md`, `paper/references.md`.
To test the rounding of values that end in 5 at the fourth decimal, I also read the matching entries of `analysis/out/final/{ham,nih}/results.json` (the file `tables.md` is generated from). No other source was used.
Line numbers refer to `paper/manuscript.md` unless stated otherwise. "S#" means a table in `tables.md`.

## Verdict

**None of the MAJOR objections from review 3 still blocks submission.** O1 is resolved as far as text can resolve it. O2 is resolved. O3 and O4 are largely resolved, with small leftovers. The confirmatory numbers (H1–H3, Holm, H3b) all match `tables.md`.

**But v0.3 is not ready to submit as it stands.** The revision added new factual errors in Results 3.3, 3.4 and 3.7. Some statements are true only at 10% but are written without that restriction. One statement, the Jaccard overlap "at most 0.12", is contradicted by Table S11. Rounding the 4-decimal table values to 3 decimals by hand gives 11 last-digit errors compared with the logged record. Placeholders remain in the back matter. None of this is a MAJOR objection in substance, and none needs a new run. But a paper whose selling point is traceability cannot go out with a Results sentence that its own supplement contradicts. About half a day of fixes (section 5).

**Expected decision at JIIM after those fixes: major revision.** Minor revision is possible but unlikely. Rejection on contribution remains a real risk (section 5).

---

## 1. Status of the previous objections

### 1a. Objections O1–O10

| # | Status | Evidence |
| --- | --- | --- |
| O1 (MAJOR) contribution and framing | **Partly resolved: the text is fixed; the underlying weakness remains** | Line 161 now says plainly that hash cleaning "changed little" and that H1 tests whether inflation is present. Line 171 says the H3 interval is wide and does not exclude a dose–response relation. Line 183 states the H2/H3 nulls with their intervals. Line 195 ends Limitations with "Five of the six confirmatory tests were not supported". The old "the contribution here is…" sentence was rewritten (line 185). The retained fraction was added, but it is misdescribed (N5 below). What text cannot fix: the one supported test is close to automatic, the effect on the full test set is small (0.006 at 10%), and the pre-registered main estimand (prereg §1, §9: the link between retained leakage and residual inflation) was not supported. This is still the most likely reason for rejection. It is not a reason to delay submission. |
| O2 (MAJOR) Cleanlab control | **Resolved** (one minor imprecision) | Lines 177 and 193(iv) now compare each arm with the reference: on NIH at 25%, Cleanlab lowered AUROC (−0.007 at 1 × k; −0.013 at 2 × k) and random removal did not (−0.001). The explanation is now removal of informative data, and the text states the consequence for budget-arm comparisons. The S8 tables report each arm against the reference. Remaining issue: "but not at 25%" is too broad (N6). |
| O3 (MAJOR) untraceable numbers and mislabelled estimand | **Largely resolved** | The composition-adjusted residual is now given for both the uncleaned and the hash-cleaned version, correctly labelled (line 163; S7h). The previously untraceable items U1–U8 are now in S1–S12 (section 1b). Leftovers: a few new untraceable numbers (section 2c) and the hand-rounding errors (section 2b). Neither is MAJOR. |
| O4 (MAJOR) missing pre-registered outputs; undisclosed deviation; placeholders | **Largely resolved** | Done: Sec. 2.10 discloses the 13 Nov analysis-code fix and the resulting fingerprint change, the values read from run logs, the error in the 5% exposure statement, and the venue change. The deviations-log header is fixed. Added: exposure fractions (Table 1, S4, S7), thresholds (S2, all reach precision 0.9), AP (Table 2, S5, S6), retained fraction (S5), default-threshold sensitivity (S5), hierarchical bootstrap (S3, S4), CheXpert U-Zeros/U-Ones and SCC→akiec (S1, S12), all-label macro AUROC (S1, S12), H2 at calibrated thresholds (S3; line 167), and the subgroup table (S10; the `[SUPPLEMENT]` placeholder is gone). Still partial: (i) calibration slope and intercept are given only for the reference models (S1), with no leaky-minus-reference differences, although line 87 lists them as outcomes; (ii) resamples used are reported only for the confirmatory estimates (S3), whereas prereg §6 says "for every estimate"; (iii) S10 has no reliability flag (prereg §6: a subgroup with fewer than half of the eligible labels is flagged unreliable), shows no "unknown" subgroup although the 13 Nov deviation entry says that subgroup "is reported", and omits HAM10000 `vienna_dias` without saying why; (iv) placeholders remain at lines 209, 215 and 221. |
| O5 exposure justification; 10% class | **Resolved** | Line 93 gives the realised exposures (1.1%/5.3% HAM10000; 1.9%/8.2% NIH), which match S4. Sec. 2.10(iii) discloses the prereg error. Line 161 gives the upper bound as 0.00999 and the class "cleaning works", both from S3. Line 97 explains that H1 tests > 0 while the δ class tests materiality. |
| O6 exposed subset | **Resolved** | Line 127 gives the exposure, the number of classes and the classes for each cell. "Any of the tested detectors" became "after hash cleaning … and after SelfClean". "No formal comparison was pre-registered" was added. Small slip: the class names are worked out from indices whose S7 column header is wrong (section 3, item 7). |
| O7 calibration mix; AP | **Resolved** | AP and recall at 1 × k are in Table 2 for all six detectors (S6 adds Cleanlab and random removal). Line 146 says the thresholds did not keep their calibration precision. |
| O8 linker caveat; tool naming | **Resolved** | The random-negative caveat appears at lines 69, 121 and 195 and in S1. The abstract (line 12) and the Table 2 caption describe the tools as representations under a common rule. "Can only favour" became "expected to favour" (line 66). |
| O9 absence-of-effect language | **Resolved** | "Above 0.004 was ruled out" (line 12). "None of the tested automated methods replaced patient identifiers" (line 191). The Brier interval is reported (line 179). Line 91 says H1–H3 p-values are one-sided and CIs two-sided. |
| O10 format, references, spelling | **Partly resolved** | Fixed: the cross-references (every "Sec." target now exists), Springer "Statements and Declarations", ethics and consent statements, the "7.5" removed, British English in the manuscript (no American spellings found; "Center" is a proper noun), the NIH pooled slope reported (line 171), and "no run failed or was repeated" softened. Unresolved: code URL/DOI and acknowledgements are still placeholders. The ethics statement still says "[Author to confirm against JIIM policy.]". `paper/references.md` still has 14 entries marked DETAILS. R-NHSADF and R-NICE-HTE12 still have no URL. R-Nguyen was still checked from the abstract only, and R-Bussola is still arXiv only. The header of `references.md` still says "JMI style". |

### 1b. Mismatches M1–M8 and untraceable items U1–U9

| # | Status | Evidence |
| --- | --- | --- |
| M1 linker AUROC | Resolved | 0.9985 and 0.9981 (line 121; S1). |
| M2 composition-adjusted estimand | Resolved | Line 163 gives both versions, correctly labelled; S7h. |
| M3 NIH H3 p | Resolved | 0.235 (line 171; S3). |
| M4 NIH H2 p | Resolved | 0.625 (line 167; S3). |
| M5 10% δ class | Resolved | 0.00999, "cleaning works" (line 161; S3). |
| M6 external TOST wording | Resolved | "Extended up to 0.020 from zero" matches the largest absolute bound in S8 (PAD-UFES-20 1%: −0.0199). |
| M7 2% exposure claim | Resolved | Line 93; Sec. 2.10(iii). |
| M8 "any detectors" overclaim | Resolved | Line 163. |
| U1 exposed-subset CIs | Resolved | S7h. |
| U2 Type 2 at 10% | Resolved | S4h/S4n. |
| U3 donor CIs | Resolved | S4h/S4n. |
| U4 size-adjusted CIs | Resolved | S7h. |
| U5 Cleanlab − random CIs | Resolved (superseded) | The text now reports each arm against the reference, from the S8 sub-tables. |
| U6 recall spread | Resolved | S3 footnote; line 171. |
| U7 per-rate Table 2 cells | Resolved | S5h/S5n (but see the rounding errors in 2b). |
| U8 "no run failed or was repeated" | Resolved | Replaced by "completed successfully" (S1: 760/760). |
| U9 partition sizes | **Partly resolved** | Training sizes and T/P counts are in S1. The validation, calib-T and calib-P counts at line 44 are attributed to Table S1 but are **not in S1** (see N7). |

---

## 2. Full number check (Abstract, Results, Tables 1–2, Discussion, Conclusion)

I checked every number against `tables.md`, rounding half away from zero. **Matching values:** all confirmatory estimates, intervals, raw and Holm p-values; H3b; recall spread; Table 1 (all 40 numeric cells); Table 2 (all 48 cells), under the stated rule; reference and external AUROCs; detector counts at line 146; exposed-subset, size-adjusted, composition-adjusted and Cleanlab/random values; calibration. Arithmetic checks pass: the split counts at line 44 add up to 10,015 (HAM10000) and 112,116 + 4 = 112,120 (NIH); 8,372/68,664 = 12.2% (line 193); the abstract has 240 words, as its comment says.

### 2a. Mismatches with `tables.md` (content errors)

| # | Line | Manuscript | `tables.md` | Problem |
| --- | --- | --- | --- | --- |
| N1 | 146 | HAM10000: "no detector exceeded a recall of … 0.18 at a removal budget of 1 × k" | S6h, 25% at 1 × k: linker 0.308, fastdup 0.183 | True only at 10%. Add "at 10%". |
| N2 | 146 | NIH, 1 × k: "the other detectors found at most 0.06" | S6n, 25% at 1 × k: fastdup 0.094, SelfClean 0.077 | True only at 10%. Add "at 10%". |
| N3 | 146 | "AP … was at most 0.16 on HAM10000 and, except for the linker (0.46), at most 0.04 on NIH" | S5h 25%: linker 0.285, fastdup 0.190. S5n 25%: linker 0.580, fastdup 0.081, SelfClean 0.062 | True only at 10%. AP rises with prevalence (rate), so also say that AP depends on the rate even though it does not depend on the threshold. |
| N4 | 146 | "the mean Jaccard overlap between any two detectors' flagged sets was at most 0.12 (Table S11)" | S11h: fastdup–linker 0.196 (25%); CleanVision–pHash 1.000 (25%). S11n: hash–pHash, hash–CleanVision and pHash–CleanVision are 1.000 at both rates | **False, and contradicted by the table it cites.** On NIH the three hash-type detectors flag the same (very few) images. Rewrite: the embedding-based and hash-based detectors flagged largely different images (Jaccard ≤ 0.20), while the three hash-type detectors flagged identical sets on NIH. |
| N5 | 161 | "These residuals equal the uncleaned inflation within sampling error (retained fraction about 1; Table S5)" | S5h: retained fraction 1.50 (10%), 0.99 (25%) | 1.50 is not "about 1". Report both values and say that the 10% ratio is unstable because its denominator is small (0.0042). |
| N6 | 177 | Cleanlab equivalent to random "at 10% … but not at 25%" | S8n: NIH 25% equivalent at 0.5 × k and 1 × k; not equivalent only at 2 × k. S8h: HAM10000 25% not equivalent at any budget | Too broad for NIH. Say "not at 25% on HAM10000 (any budget) or at 25%, 2 × k on NIH". |
| N7 | 44 | Validation 12,079/1,006, calib-T 6,348/805 and calib-P 4,062/194 "(Table S1 …)" | S1 has T, P, train and excluded counts only | The numbers are consistent (they sum to the dataset totals) but are not in the cited table. Add the columns to S1 from `split_counts.json`, or cite the split manifest. |
| N8 | 179 | HAM10000 Brier "fell by 0.002 (0.0004 to 0.0041)" | S9h: −0.0022 (−0.0041 to −0.0004) | Mixed precision, and the sign is flipped. Write "changed by −0.0022 (−0.0041 to −0.0004)". |

### 2b. Errors from rounding twice (match `tables.md` under the rule, but wrong compared with the logged record)

The manuscript gets most 3-decimal values by rounding the 4-decimal table values again. Where the fourth decimal is 5, this double rounding can move the third decimal. I checked every such value against `results.json`. **11 values are one unit too large in magnitude:**

| Line | Value in manuscript | Logged value | Correct at stated precision |
| --- | --- | --- | --- |
| Table 1 (Type 1, 10%, HAM upper) | 0.014 | 0.013478 | 0.013 |
| Table 1 and line 125 (Type 3, 25%, HAM upper) | 0.018 | 0.017472 | 0.017 |
| Table 1 and line 125 (donor, 25%, HAM) | −0.003 | −0.002460 | −0.002 |
| Table 1 (Type 3, 1%, NIH) | −0.001 | −0.000489 | 0.000 |
| Lines 127 and 163 (HAM exposed, uncleaned, 25%) | 0.039 | 0.038491 | 0.038 |
| Line 163 (composition-adjusted, hash, 10%, upper) | 0.009 | 0.008495 | 0.008 |
| Line 167 (NIH H2 upper) | 0.003 | 0.002483 | 0.002 |
| Line 177 (NIH Cleanlab 2 × k, upper) | −0.008 | −0.007492 | −0.007 |
| Line 146 and Table 2 (NIH linker recall at 1 × k) | 0.46 | 0.454973 | 0.45 |
| Table 2 (NIH pHash recall at 1 × k) | 0.03 | 0.024589 | 0.02 |
| Table 2 (HAM SelfClean recall, 25%) | 0.01 | 0.004999 | 0.00 |

The other values that end in 5 at the fourth decimal round correctly (for example NIH Type 1 25% upper 0.019529 → 0.020; NIH Type 3 25% upper 0.003524 → 0.004; HAM H3 lower −0.009520 → −0.010; recall spread 0.125466 → 0.13). **Fix:** have `make_tables.py` write Table 1, Table 2 and every in-text value at the precision the manuscript prints, so that no number is rounded by hand. None of these errors changes any conclusion.

### 2c. Numbers not in `tables.md`

| Line | Number(s) |
| --- | --- |
| 44 | Validation, calib-T and calib-P counts (N7). |
| 101 | 121.5 h, 10.7 h, 110.8 h of run time; GPU model. |
| 121, 195 | CheXpert "five findings"; pneumonia and pneumothorax "had fewer than 20 positive images". `results.json` H5 `labels_used` has five indices, but `tables.md` gives neither the count nor the names. |
| 127 | Class names "bkl, mel, nv" and "all five classes". S7h gives indices only, under a wrong header (section 3, item 7). |

The status line (line 4) and the comment at line 117 claim that every number comes from `tables.md`. That is not yet true. The Introduction's numbers from the literature (29%–55%, 41%) are properly cited to references and are outside this rule.

**Count: 8 content mismatches (N1–N8, of which N4 is a factual error contradicted by the cited table, and N1–N3 and N5 are substantive), 11 double-rounding errors in the last digit, and 4 groups of untraceable numbers.**

---

## 3. New problems introduced or left by the revision

1. **"Exact copies were always found"** (line 12), "common automated detectors remove exact copies" (line 183) and "Common automated duplicate detectors removed exact copies" (line 201). By design (prereg §5.4 grid; S5), only the hash baseline and SelfClean were applied to Types 1 and 2. Four of the six representations were never tested on exact copies. Write "the two detectors applied to exact copies (hash baseline, SelfClean) found all of them".
2. **"Cleaning works" next to a retained fraction of 1.50** (line 161). The pre-registered class label is accurate as a rule (upper bound < δ), but in this cell cleaning removed 4% of the leaks and changed nothing. Readers will take the label literally. Keep the class but explain it in prose: "below δ (not material); the label does not mean that cleaning removed the inflation".
3. **Hierarchical bootstrap for H3 not mentioned.** S3 shows a HAM10000 H3 hierarchical interval of 0.0070 to 0.1010, which excludes zero, while the primary interval does not. Line 161 says the hierarchical bootstrap "gave similar intervals" (true for H1), but 3.6 is silent. A reviewer who opens S3 will suspect selective reporting. Add one sentence: the hierarchical interval excludes zero but is anti-conservative with 10 seeds (prereg §6), which is why it was not pre-registered as primary.
4. **The subgroup table shows something the text does not mention.** In S10h at 25%, uncleaned and cleaned residuals are classed "inflation survives" for image sources rosendahl (0.031) and vidir_modern (0.028), while vidir_molemax is about 0. Line 179 says "none is interpreted", which follows the prereg (H4 exploratory). But one descriptive sentence, plus the missing reliability flag and an explanation of the missing `vienna_dias` and "unknown" subgroups (O4, partial), would pre-empt the question. A likely explanation is that multi-image lesions, and so the pool P, are concentrated in some sources. If that is checked, it should be stated as descriptive, not as a result.
5. **"Calibration changed little"** (line 179) is supported by one cell only. In S9h, HAM10000 Brier at 25% changed by −0.0060 (−0.0093 to −0.0028) uncleaned and −0.0049 (−0.0078 to −0.0020) after hash cleaning. These intervals exclude zero. The changes are still small, but say so, rather than generalising from the 10% cell.
6. **Post-hoc rule for displaying the retained fraction.** `make_tables.py` (line 175) shows the retained fraction only when |uncleaned| ≥ 0.002. This cut-off is not in prereg §6 and not in the deviations log. It is sensible, but disclose it in the S5 note (already partly done) and in Sec. 2.10. On NIH every Type 3 retained fraction is therefore "n/a". Say this in the text.
7. **Wrong column header in `make_tables.py`/S7.** "Labels used (index into eligible)" is wrong for HAM10000. The indices are into the full seven-class list `HAM_DX = [akiec, bcc, bkl, df, mel, nv, vasc]` (`src/medimg_leakage/data.py` line 129): index 5 is nv, and there are only five eligible labels. For NIH, Hernia is last in `NIH_LABELS`, so the two readings agree. Print label names instead of indices.
8. **Sec. 2.10(ii) lists three values read from run logs, but there are more.** The exposure fractions in Table 1/S4 and all of S12 (all-label AUROC differences and external sensitivity differences) are also computed from `runs.csv`, not from the frozen analysis (`make_tables.py` lines 150–152 and 259–270). The deviations-log entry of 14 Nov (a) covers this in general ("seed means of logged per-run values"), but the manuscript sentence is incomplete.
9. **The linker's best epoch is the last allowed epoch** (epoch 10 of at most 10, both datasets; S1). The linker may be under-trained, which would understate the best automated method's recall, and that recall is central to the practical message. Add one clause to Limitations.
10. **"Kept little of their precision on same-patient leakage"** (line 193(ii)) generalises too far. The NIH linker had precision 0.71 (10%) and 0.87 (25%), and the NIH hash flags almost nothing, at precision 1.0 (S5n). Restrict the claim to the hash baseline on HAM10000 and SelfClean on NIH, as line 146 does.
11. **Minor.** Cleanlab also lowered NIH AUROC compared with the reference at 10%, 2 × k (−0.0048, −0.0080 to −0.0016; S8n). This supports the O2 interpretation and is worth adding. The lower bound "0.000" for NIH Type 2 at 10% in Table 1 is −0.0003 in S4n: print "−0.000", or 4 decimals, so that the interval does not look one-sided.

**British English:** no slips found in the manuscript. "Radiologist-labeled" appears in `references.md` (R-Saporta), not in the manuscript. **Cross-references:** every "Sec." and "Table S#" target exists. The supplementary tables are split h/n (S4h/S4n …), and the text cites them as S4, S5 and so on. That is acceptable if the supplement says so.

**Causal and clinical language:** appropriate. Line 189 correctly labels the explanation of the dataset difference as a hypothesis. Line 197 and the Conclusion state research use only. The Commercial-use statement (line 217) is clear. It should also mention the non-commercial ImageNet, SelfClean and fastdup weights (prereg §10).

---

## 4. `analysis/make_tables.py` audit

- **Computes no tests: confirmed.** It reads `results.json`, `holm.json`, the threshold JSONs, `split_counts.json`, `linker_emb.json` and `runs.csv`. It formats estimates, intervals and p-values from those files. It computes only (a) seed means and ranges of per-run values (S1, S4 exposure, S12), (b) the retained-fraction ratio and (c) means of the per-seed Jaccard values. No p-value, interval or test is computed.
- **Rounding: correct as implemented.** `Decimal(str(x)).quantize(..., ROUND_HALF_UP)` rounds half away from zero, and negative zero is printed as "0.000". The problem is upstream: the manuscript rounds the script's 4-decimal output by hand (section 2b).
- **Robustness:** S1 says "10 seeds" but does not check the count. I checked `runs.csv`: 10 reference runs per dataset, seeds 0–9. A one-line assertion is recommended. S4 and S12 select uncleaned runs with `"calibrated" in note`, a fragile string match. It gives the right seed counts here (10), but an assertion on the seed count would make it safe.
- **Missing:** a reliability flag column in S10, labels used for subgroups and external sets, and resamples used for the non-confirmatory estimates.

---

## 5. Verdict

**Unresolved MAJOR objections that should block submission: none.** O1 is mitigated as far as text allows. O2 is resolved. O3 and O4 are reduced to minor leftovers.

**Must fix before submission (about half a day, no new runs):**
1. N1–N4 at line 146: add "at 10%" and correct the Jaccard sentence against S11.
2. N5–N8 (retained fraction 1.50; Cleanlab at 25% on NIH; partition counts not in S1; Brier sign and precision).
3. Generate every manuscript-precision value by script, which fixes the 11 double-rounding errors (2b), and put the untraceable items (2c) into `tables.md`.
4. Item 1 of section 3: "exact copies always found" means found by the two detectors tested.
5. Item 3 of section 3: disclose the H3 hierarchical interval.
6. Placeholders (lines 209, 215, 221), and the DETAILS entries and URLs in `references.md`.

Should fix: section 3 items 2 and 4–10, and the O4 leftovers (subgroup reliability flag, missing subgroups, calibration slope/intercept differences, resamples used for every estimate).

**Expected decision at JIIM (after the must-fix list): major revision.** Minor revision is possible if the reviewers value a pre-registered, well-controlled benchmark with honest nulls, but I would not plan on it. Rejection is a real risk; my estimate is roughly one in three.

**The realistic main risk is contribution and significance, not rigour.** A reviewer will argue three things. (i) The only supported test (H1) follows from near-zero detector recall plus uncleaned inflation, which prior work had already suggested [R-Groger2024; R-Huang]. (ii) The effect on the full test set is 0.006–0.013 AUROC, and NIH shows no inflation at all. (iii) The pre-registered main estimand (H3) and the detector comparison (H2) were not supported, and the tools were tested as representations rather than end to end, which weakens the message for users of those tools. The best defence is already in the text: the exposed-subset effect of about 0.04–0.06, the size, composition and unexposed controls, pre-registration with disclosed deviations, and the dataset dependence. The cover letter should lead with these and present the paper as a negative-results methods benchmark for evaluators, not as a detector paper. Even after the fixes above, a referee who opens the supplement and checks numbers is the second risk. That is why the must-fix list matters more than its effort suggests.
