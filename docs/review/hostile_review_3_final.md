# Hostile review 3 (final draft): Paper 3 manuscript v0.2

Reviewer role: independent, sceptical reviewer for the Journal of Imaging Informatics in Medicine (JIIM). Reviewed 14 Nov 2026.
Files read: `paper/manuscript.md` (v0.2), `analysis/out/final_results.md`, `docs/prereg/prereg_v0.8.md`, `docs/prereg/deviations_log.md`, `docs/prereg/FROZEN.md`, `docs/power_check.md`, `paper/references.md`, and `analysis/analyze.py` (lines 440–595, to check the composition-adjusted, exposed-subset, H3 and control estimands).
Line numbers below refer to `paper/manuscript.md` unless stated otherwise ("FR" = `final_results.md`).

## Verdict

**Major revision. Not ready to submit.** The design is careful, pre-registered and largely reported honestly. The confirmatory numbers (H1–H3, Holm) match the record. But four MAJOR objections are unresolved, and each one alone would get a "major revision" at JIIM:

1. The contribution is thinner than the paper claims. The pre-registered main estimand (the link between retained leakage and residual inflation: H3), and H2, were both not supported. The one supported test (H1) follows almost automatically from low detector recall plus uncleaned inflation, which prior work already reports.
2. The Cleanlab negative-control result is misread. On NIH there was no inflation to remove, so "Cleanlab left less inflation than random" cannot be right as worded.
3. Several numbers in the manuscript cannot be traced to the logged analysis record, and one is labelled as a different estimand from the one in the record.
4. Pre-registered outputs are missing (exposure fractions, threshold table, AP, sensitivity analyses, subgroup table), a post-freeze change to the frozen analysis code is not disclosed, and a supplement placeholder is still in the text.

None of these needs a new GPU experiment. All can be fixed from existing outputs (`results.json`, `cells.csv`) plus text changes; estimated effort 2–4 days. Even after the fixes, a reviewer could reject on contribution (small effect, 5 of 6 tests null), so the framing fix (objection 1) matters most.

---

## 1. Ten most likely reviewer objections (ranked)

### O1 (MAJOR): H1 is close to automatic, and the claimed main contribution (H3) failed

**Objection.** At the calibrated threshold the hash baseline removed about 4% of Type 3 leaked images on HAM10000 (recall 0.04 at 10%; Table 2) and 0% on NIH. "Inflation survives cleaning" therefore just restates "Type 3 leakage inflates HAM10000" plus "hashing barely removes it". The second half is already reported (Gröger et al. 2024; Huang et al. 2026, both cited at line 23). The residual after cleaning (0.0062) is even larger than the uncleaned inflation (0.0042) at 10% (FR lines 37, 49). That is noise, and it shows that cleaning made no measurable difference. The pre-registration names the "quantified link between retained leaks and residual inflation" as the contribution (prereg §9, §1 "That link is the main estimand"). That link is H3, and H3 was not supported on either dataset (Holm p = 0.20, 0.76). H2 was also not supported. Line 184 claims "the contribution here is the evaluator's quantity, residual inflation after cleaning", but on the evidence that quantity is roughly the uncleaned inflation.
**Why it matters.** JIIM reviewers will ask what is new beyond "generic deduplication misses same-patient images", and they will treat a 0.006 AUROC full-test-set effect as small.
**Evidence.** FR lines 28–39, 49–50, 61; manuscript lines 23, 27, 158, 178, 184; prereg §1 and §9.
**Smallest fix (text, about 1 day).** (a) Reframe the contribution honestly. The paper is a pre-registered, controlled benchmark showing that (i) at realistic operating points the tested detectors remove almost no same-lesion/patient leakage, (ii) on HAM10000 the inflation that remains is concentrated in exposed lesions (about 0.04–0.06 on the exposed subset), and (iii) whether same-patient leakage inflates performance depends on the dataset (HAM10000 yes, NIH no), even with matched size and donor controls. Present the H2/H3 nulls as informative, with intervals: the H3 slope interval (−0.010 to 0.113) is wide, so the design could not rule out a meaningful dose-response, and that should be said. (b) State plainly in Results 3.4 that the hash detector removed about 4% of leaked images, so H1 tests whether uncleaned inflation exists, not whether cleaning partly works. (c) Report the pre-registered retained fraction (residual / uncleaned; prereg §6), which shows this directly. (d) Remove "the contribution here is..." at line 184, or rewrite it as above.

### O2 (MAJOR): the Cleanlab negative-control result is misinterpreted

**Objection.** Line 172 and line 190 say Cleanlab "left less inflation than random removal" at 25%, including NIH at 2 × k (−0.012). On NIH, uncleaned Type 3 inflation at 25% is 0.0012 (−0.0012 to 0.0035) (FR line 50), and the null branch applies. There was no inflation to remove. A Cleanlab-minus-random difference of −0.012 on NIH therefore means removing 2 × k = about 6,400 label-issue-ranked images lowered AUROC compared with removing random images: a loss of performance, not a removal of inflation. The same confound (targeted removal of hard or informative examples lowers AUROC whether or not they are leaked) applies to HAM10000. The proposed explanation at line 190 (leaked images with disagreeing labels are ranked high) cannot explain the NIH effect.
**Why it matters.** A reviewer will see a control interpreted in the direction that suits the narrative, and will ask whether the same targeted-removal confound affects the detector arms at 2 × k (the budget arm's residuals mix "leakage removed" with "useful data removed").
**Evidence.** FR lines 50, 53, 68; manuscript lines 172, 190.
**Smallest fix (text plus existing outputs, about 0.5 day).** Re-word: "Cleanlab-ranked removal lowered test AUROC compared with random removal at 25% (NIH at 2 × k, where there was no measurable inflation; HAM10000 at every budget). Because this happened on NIH without inflation, the most likely explanation is that removing label-issue-ranked images removes informative training data, not leaked data." Then state the consequence: budget-arm residuals at large budgets can be pushed down by removing useful data, which biases comparisons between scorers that remove hard examples. From `results.json`, report Cleanlab@budget and random@budget each against the reference (not only against each other), so readers can see which arm moved.

### O3 (MAJOR): numbers in the manuscript that are not in the logged record, and one mislabelled estimand

**Objection.** The project rule, and the manuscript's own claim at line 114 ("Source of every number: analysis/out/final_results.md"), is broken for several numbers. Most serious: the composition-adjusted residual at line 160 is described as "after hash cleaning" (0.004 at 10%, 0.015 at 25%). FR line 70 reports only the **uncleaned** composition-adjusted value (0.0022 at 10%, 0.0153 at 25%). The code computes both versions (`analyze.py` lines 586–589), so the manuscript value may exist in `results.json`, but it is not in the record, and at 10% the manuscript value (0.004) differs from the recorded uncleaned value (0.002). Full list in section 2.
**Why it matters.** Traceability is the paper's main selling point (pre-registration, frozen code, run IDs). One untraceable or mislabelled number undermines that with a reviewer or an auditor.
**Smallest fix (existing outputs, about 0.5 day).** Regenerate `final_results.md` (or a supplementary table built from `results.json` by script) so that it contains every number the manuscript uses, with intervals. Report both composition-adjusted versions (uncleaned − donor and hash-cleaned − donor) and label them correctly.

### O4 (MAJOR): pre-registered outputs missing; post-freeze deviation not disclosed; unfinished text

**Objection.** The prereg commits to outputs the manuscript does not report:
- exposure fraction for every H1/H2 cell (prereg §5.2, §6). These are needed to interpret the dilution argument at lines 180 and 184;
- the calibrated threshold values in a methods table (prereg §5.3), and which detectors failed to reach precision 0.9 and were "flagged" (line 74 describes the rule, but no detector is named);
- detector AP (prereg §6, secondary). AP is never reported, yet H3b compares recall with AP;
- the retained fraction (prereg §6);
- default-threshold sensitivity for CleanVision and fastdup (line 74 promises it; 10 conditions per dataset were run);
- hierarchical-bootstrap sensitivity (line 92 promises it);
- CheXpert U-Zeros/U-Ones and the PAD-UFES-20 SCC→akiec sensitivity (line 39 promises them);
- macro AUROC over all labels (prereg §6);
- calibration slope and intercept (line 88 lists them);
- the number of bootstrap resamples dropped (prereg §6);
- the subgroup table (line 174 is a placeholder: "[SUPPLEMENT: ...]").

Also, `deviations_log.md` records a post-freeze change to the frozen `analysis/analyze.py` (13 Nov bug fix; hash no longer matches FROZEN.md), and that three descriptive quantities come from per-run logs, not from the frozen analysis. The manuscript's methods say nothing about deviations. Line 31 implies the frozen fingerprints still hold. The deviations table header still reads "(none; pre-registration not yet frozen)", which is stale and contradicts the entries below it.
**Why it matters.** Reviewers who check a pre-registration look first for promised-but-missing analyses and undisclosed deviations. Either one turns a strength into a credibility problem.
**Smallest fix (existing outputs plus text, 1–2 days).** Add a "Deviations from the pre-registration" paragraph in Sec. 2 (the analysis-code bug fix, the venue change, and the three descriptive quantities read from run logs). Add a supplementary table for each missing output, generated by script from `results.json`/`cells.csv`. Where an output was not computed, say so explicitly. Fill the subgroup supplement. Fix the deviations-log header.

### O5 (MODERATE): wrong exposure justification for dropping 5% from H1; 10% cell classification depends on the fourth decimal

**Objection.** (a) Line 94 (copied from prereg §3) says that at 1% and 5% "at most about 2% of test groups are exposed". `docs/power_check.md` gives that bound only for 1% (NIH 2.1%, HAM 1.1%). At 5% the same method (one leaked group per injected image, capped by pool groups) gives up to about 10% on NIH (638 images; 638 / 6,162 test patients = 10.4%) and about 5% on HAM10000 (80 / 1,494 lesions = 5.4%). The statement is factually wrong for 5%. (b) Line 158 classes the HAM 10% cell as "cleaning works" (upper bound < δ). The recorded upper bound is 0.0100 (FR line 37), so the class depends on the fifth decimal and is not in FR. Line 180 then says "the estimate and its upper bound lie below" 0.01, which cannot be shown at the reported precision. (c) Readers will find "H1 supported" next to "classed cleaning works" at 10% contradictory unless the difference between the two rules is explained.
**Fix (text plus existing outputs, about 2 h).** (a) Correct the sentence: say "at 1% at most about 2%, and at 5% at most about 5% (HAM10000) to 10% (NIH) of test groups are exposed", and say that 5% was descriptive by pre-registration. Report the realised exposure fractions (O4). Note that the prereg wording itself was inaccurate; this is a disclosure, not a change of design. (b) Report the upper bound to four decimals and the class from `results.json`. If it is not strictly below 0.01, class the cell as inconclusive. (c) Add one sentence explaining that H1 tests > 0, while the δ class tests materiality.

### O6 (MODERATE): exposed-subset estimates rest on few labels and untested "no change with cleaning" claims

**Objection.** The exposed subset at HAM 10% is about 160 lesions. With the rule of at least 20 positives and 20 negatives per label within the subset (prereg §6), probably only one to three of the five classes qualify. The label set used (`labels_used` in `results.json`) is not reported, so "macro AUROC" on the exposed subset may be one or two classes. Lines 160, 178 and 180 say exposed-subset inflation "was no smaller" / "did not change with cleaning". No cleaned-minus-uncleaned test on the exposed subset was run or reported, so this is absence of evidence. Line 178 also says "after cleaning with any of the tested detectors", but exposed-subset results exist only for the hash baseline and SelfClean (FR line 57; `analyze.py` line 558). That is an overclaim.
**Fix (existing outputs plus text, about 0.5 day).** Report the exposure fraction, the number of images and the labels used for each exposed-subset estimate. Replace "any of the tested detectors" with "the hash baseline or SelfClean". Replace "did not change" with "was similar (0.050 uncleaned; 0.055 after hash; 0.061 after SelfClean at 10%; no formal comparison was pre-registered)".

### O7 (MODERATE): the calibration mix drives the headline recall; AP not reported

**Objection.** One threshold per detector was set at precision ≥ 0.9 on a 1:1:1 mix of exact, perturbed and same-patient leakage. Exact copies are trivially separable, so such a threshold sits near exact matching, and low Type 3 recall partly follows from that choice. The paper justifies it as realistic (line 74), which is reasonable, but a reviewer will want detector ranking ability that does not depend on the threshold. The budget arm helps, but at 1 × k recall was still only 0.02–0.06 for hash and SelfClean (line 164). AP, which answers this directly and is a pre-registered secondary outcome, is missing. Also, the hash baseline at its calibrated threshold had precision 0.11 on HAM Type 3 (line 154), far from the calibration target of 0.9. The paper discloses this, but should say clearly that the threshold rule does not transfer.
**Fix (existing outputs, about 2 h).** Add per-detector AP (and recall at 1 × k for all eight scorers) to Table 2 or a supplementary table. Say in the Discussion that the calibrated-threshold recall reflects the mixed-type calibration, and that the budget-arm recall and AP show ranking ability without that dependence.

### O8 (MODERATE): the linker's validation AUROC is presented without its caveat; detectors not run end to end

**Objection.** Line 118 reports linker verification AUROC 0.999 on both datasets. Test-time recall was 0.32 (NIH) and 0.06 (HAM). Prereg §9 requires stating that the validation pairs use random different-group negatives, so the AUROC is an easy-case sanity check. The manuscript omits that caveat, and the 0.999 reads as a strong detector. (The NIH value is also mis-rounded; see section 2.) Separately, "SelfClean" and "fastdup" are not the tools run end to end. The methods and limitations say so, but the abstract and Table 2 name the tools without qualification. Prereg §9 commits to "the title and abstract say so". The title does ("detector representations"); the abstract only says "six detector representations" and then names results by tool. Tool developers reviewing will object.
**Fix (text, about 1 h).** Add the random-negative caveat next to the linker AUROC and in Limitations. In Table 2's caption, and once in the abstract, say "tool representation scored by maximum cosine similarity to T". The claim that the transductive SelfClean fit "can only favour SelfClean" (lines 67, 192) is asserted, not shown. Soften it to "is expected to favour".

### O9 (MINOR): small-effect and absence-of-effect language

**Objection.** Line 12: "On NIH ChestX-ray14, same-patient leakage did not inflate AUROC even uncleaned". The evidence is that inflation above 0.0035 was ruled out (upper bound), and exposed-subset differences were −0.001 to 0.002. Line 186: "patient identifiers remain the only reliable safeguard" goes beyond what was tested (only six representations and one linker). Line 174 says "calibration changed little" while the HAM Brier difference interval (−0.004 to −0.0004; FR line 71) excludes zero. Line 168 gives a one-sided p of 0.039 next to a two-sided 95% CI that includes zero, with no explanation.
**Fix (text, about 1 h).** "No inflation larger than 0.004 macro AUROC was detected on NIH". "Patient identifiers remain the reference; none of the tested automated methods replaced them". Report the Brier interval and note that it excludes zero but is tiny. Say that H1–H3 p-values are one-sided and the CIs two-sided.

### O10 (MINOR): format, references, cross-references, spelling

**Objection.**
- "Section 7" / "Sec. 7" (lines 31, 41, 72) points to a section that does not exist.
- The back matter is in SPIE JMI format ("Disclosures", "Code, Data, and Materials Availability", "Biography"), not JIIM/Springer "Statements and Declarations". There is no ethics statement (public de-identified data: state that ethics approval was not required) and no consent-to-publish statement.
- The repository URL and DOI are placeholders. Acknowledgments say "[Author to complete.]".
- References: 13 of 25 entries are still marked DETAILS (pages, DOI or author list missing), R-NHSADF and R-NICE-HTE12 have no URL, R-Bussola is arXiv only, and R-Nguyen was checked from the abstract only.
- Line 23: "average precision of 7.5": give the units (per cent?) as the source states them.
- The spelling is American throughout ("recognize", "favor", "labeled", "generalization"), and the comment at line 8 says "American spelling". That contradicts the deviations log (JIIM: British English at typesetting) and the repository rule (British English in prose).
- Line 118: "no run failed or was repeated" is not in FR (FR records only that all runs succeeded). Confirm it from `run_log.csv` or drop it.
- The NIH pooled H3 sensitivity (−0.001) is reported in FR but omitted at line 168, which reports only the HAM pooled value. Report both.
**Fix (text, about 0.5 day).** Fix the cross-references, convert to Springer back matter, add ethics and consent statements, complete reference details from publisher records, convert to British English, and add the NIH pooled slope.

---

## 2. Number check (Abstract, Results, Tables 1–2, Discussion against `final_results.md`)

All confirmatory numbers (H1, H2, H3 estimates, intervals, raw and Holm p) match FR after rounding, apart from the minor rounding items below. Arithmetic cross-checks pass: the split counts at line 45 add up to 10,015 (HAM) and 112,116 + 4 excluded = 112,120 (NIH); the precision values at line 154 agree with flagged and clean counts; the Table 2 recalls at 10% agree with k = 161 (HAM) and 1,277 (NIH) and the counts in FR line 61; run time 10.7 + 110.8 = 121.5 h.

### 2a. Mismatches and rounding errors

| # | Line | Manuscript | FR | Problem |
| --- | --- | --- | --- | --- |
| M1 | 118 | Linker verification AUROC "0.999 ... on both datasets" | HAM 0.9985, NIH 0.9981 | NIH rounds to **0.998**, not 0.999. |
| M2 | 160 | Composition-adjusted residual "after hash cleaning" 0.004 (0.000 to 0.009) at 10%, 0.015 (0.008 to 0.022) at 25% | Composition-adjusted, **uncleaned**: 0.0022 (10%), 0.0153 (25%); hash-cleaned version not recorded | Estimand mislabelled or not in record; 10% value differs (0.004 vs 0.002). |
| M3 | 168 | NIH H3 p = 0.23 | 0.235 | Rounds half-up to 0.24. Use 0.24, or give three decimals. |
| M4 | 164 | NIH H2 p = 0.62 | 0.625 | Rounds half-up to 0.63. Minor; use three decimals. |
| M5 | 158, 180 | 10% cell "classed cleaning works"; "estimate and its upper bound lie below" δ | Upper bound 0.0100; class not recorded | Cannot be shown at the reported precision (O5). |
| M6 | 174 | External TOST "90% intervals reaching up to 0.02 from zero" | "90% intervals about ±0.012–0.020 wide" | Different description (distance from zero vs width). Reconcile from `results.json`. |
| M7 | 94 | "at most about 2% of test groups are exposed" at 1% and 5% | power_check.md: 2.1%/1.1% at 1% only; about 5–10% at 5% | Factual error for 5% (O5). |
| M8 | 178 | Exposed-subset inflation not smaller "after cleaning with any of the tested detectors" | Exposed subsets recorded for hash and SelfClean only | Overclaim (O6). |

### 2b. Numbers that cannot be traced to `final_results.md` (must be added to the record or removed)

| # | Line | Number(s) |
| --- | --- | --- |
| U1 | 124 | Exposed-subset CIs: 0.039 (0.011 to 0.067), 0.050 (0.027 to 0.072), 0.039 (0.025 to 0.052). FR has point estimates only. |
| U2 | Table 1 (132) | Type 2 at 10%: HAM 0.003 (−0.006 to 0.012), NIH 0.003 (−0.000 to 0.007). Not in FR. |
| U3 | Table 1 (136) | Type 4 donor at 10%: HAM 0.002 (−0.002 to 0.006), NIH −0.001 (−0.003 to 0.002). Not in FR. The points agree with FR's composition-adjusted values; the CIs are untraceable. |
| U4 | 160 | Size-adjusted CIs (0.001 to 0.010; 0.007 to 0.019). FR has points only (0.0054, 0.0126). |
| U5 | 172 | Cleanlab − random CIs: −0.008 (−0.015 to −0.002) at 1 × k on HAM; −0.012 (−0.016 to −0.009) on NIH. FR has points only. |
| U6 | 168 | "recall spread ≥ 0.10 in all six rate × budget strata on both". FR says only "identifiable on both". |
| U7 | Table 2 (147–152) | Per-rate values given in FR only as ranges or bounds: HAM SelfClean 0.01/0.00/0.01/0.01 (FR "≤ 0.006"); NIH fastdup 0.04/0.03/0.03/0.02 (FR "0.02–0.04"); NIH SelfClean 0.01 each (FR 0.007–0.009). Consistent, but the individual cells are not recorded. |
| U8 | 118 | "no run failed or was repeated". |
| U9 | 45 | Partition sizes (68,664 / 6,004 training etc.). Not in FR. Arithmetic is consistent; cite the split manifest. |

**Count: 8 mismatches or rounding errors (M1–M8), of which 2 are substantive (M2, M8) and 2 are factual or interpretive (M5, M7), plus 9 groups of numbers not traceable to the record (U1–U9).**

The values in Table 1 rows Type 1 (10%, 25%), Type 2 (25%), Type 3 (10%, 25%) and Type 4 (25%) match FR after rounding. Several upper bounds round from a trailing 5 (for example 0.0135 → 0.014, 0.0175 → 0.018, 0.0035 → 0.004, 0.0195 → 0.020). These are acceptable under round-half-up, but generate the table by script so that rounding is consistent.

---

## 3. Overclaiming, causal language, research-use and limitations

**Causal language.** It is mostly appropriate. Injection is a controlled intervention, so "leakage inflated AUROC" is a defensible causal statement inside the design. Problems:
- Line 178: "no smaller ... after cleaning with any of the tested detectors". This is an overclaim (two detectors only) and asserts absence (O6).
- Line 180: "it did not change with cleaning". This is untested; reword.
- Line 12: "did not inflate AUROC even uncleaned". This asserts absence; give the bound (O9).
- Line 186: "patient identifiers remain the only reliable safeguard". This is beyond the evidence (O9).
- Lines 172 and 190: "left less inflation". This is the wrong mechanism on NIH (O2).
- Lines 67 and 192: "can only favor SelfClean". Asserted, not shown (O8).
- Line 182: the dataset-difference explanation is correctly labelled "a hypothesis, not a result". Good.
- Line 184: "The contribution here is ..." overstates the contribution, given that H2 and H3 failed (O1).

**Research use only.** Adequate in substance. Line 194 states that no model is diagnostic or clinically validated, and line 186 says local validation is required. Add one sentence to the Availability statement and the Conclusion: the trained models and pipeline are research evidence only, and the non-commercial terms of HAM10000 (and of ImageNet-initialised and SelfClean/fastdup weights; prereg §10) mean that derived models cannot be used commercially. The licence point is implied at line 206 but not stated as a commercial-use restriction.

**Limitations (lines 192–194).** Good coverage. Missing items:
1. The linker's validation AUROC uses random negatives (prereg §9 requires this; O8).
2. The donor pool does not match P's composition (all calibration images vs follow-up images of multi-image groups; prereg §5.2 and §9 require this).
3. Targeted removal (Cleanlab, and detectors at 2 × k) can lower AUROC by removing informative data, which confounds budget-arm residuals (O2).
4. The exposed-subset macro AUROC uses a reduced label set (O6).
5. The ground-truth patient IDs in NIH are themselves a limitation (prereg §9 "Ground truth depends on ID quality").
6. One dataset per modality, and HAM10000's small T (1,606 images), make HAM intervals wide. The power check expected many HAM cells to be inconclusive.
7. A pre-freeze dry run evaluated classifiers on T (disclosed in 2.9; also list it in Limitations, as prereg §9 requires).

---

## 4. Pre-registration fidelity (prereg v0.8 against the manuscript)

| Item | Prereg v0.8 | Manuscript | Finding |
| --- | --- | --- | --- |
| H1 test | IUT over 10% and 25%, one-sided t, hash calibrated | Same (lines 94, 158) | Faithful. |
| H1 δ class | Descriptive; not the H1 test | Reported for 10% and 25% | Faithful, but the 10% class is unverifiable at 4 dp (M5). |
| 1%/5% exclusion | Justified by "at most about 2% exposed" | Same wording (line 94) | The justification is wrong for 5% in both the prereg and the manuscript (M7). Disclose the error; the design itself is unchanged. |
| H2 | SelfClean@1k − hash@1k, Type 3 10%, one-sided, 10 seeds; "materially less" rule | Same (lines 95, 164) | Faithful. The calibrated-threshold descriptive comparison (prereg §3, H2) is **not reported**. |
| H3 | Stratum fixed effects; identifiable if spread ≥ 0.10 in at least 3 of 6 strata; recall = mean over seeds 0–4 | "at least half of the strata"; spread in all six | Faithful (half of 6 = 3). Code matches (`analyze.py` line 516). |
| H3 pooled sensitivity | Reported | HAM only | NIH pooled value omitted (O10). |
| H3b | Within-rate Spearman, hierarchical-bootstrap interval, secondary | Reported as secondary | Faithful; the p-value (0.82, 0.59) is not given in the manuscript. |
| Holm family | Always six; non-identifiable enters with p = 1 | Six | Faithful. |
| Null branch | Interpretive; at 25%, upper bound < δ | Applied to NIH Type 3 "at every rate" | Faithful (stricter). |
| H4 calibration / subgroups | ECE, Brier with intervals; slope and intercept; subgroups with reliability flag | ECE and Brier for one cell; subgroups placeholder | **Incomplete** (O4). |
| H5 | TOST, inconclusive if failed; PAD-UFES-20 descriptive | Reported as inconclusive | Faithful. |
| Negative controls (i)–(iv) | Rate 0, Cleanlab vs random, donor, unexposed | All reported | Faithful in the test; **misinterpreted** for Cleanlab (O2). |
| Composition-adjusted residual | "reported beside every H1 cell" | Hash-cleaned version given; record has the uncleaned version | Mismatch (M2). |
| Retained fraction | Primary-outcome companion | Not reported | **Missing** (O4). |
| Exposure fraction | Reported for every H1/H2 cell | Not reported | **Missing** (O4). |
| Threshold values | Copied into the methods table | Not reported | **Missing** (O4). |
| Detector AP | Secondary | Not reported | **Missing** (O4, O7). |
| Default-threshold sensitivity | CleanVision and fastdup, Type 3 × 5 rates | Promised (line 74), not reported | **Missing** (O4). |
| Hierarchical bootstrap sensitivity | Reported alongside | Promised (line 92), not reported | **Missing** (O4). |
| CheXpert U-Zeros/U-Ones; SCC→akiec | Sensitivity | Promised (line 39), not reported | **Missing** (O4). |
| All-label macro AUROC | Secondary | Not reported | **Missing**. |
| Bootstrap resamples dropped | Reported for every estimate | Not reported | **Missing**. |
| Post-freeze deviations | Logged in `deviations_log.md` | Not mentioned | **Undisclosed**: the 13 Nov analysis-code bug fix (hash change to the frozen file), and the descriptive values read from run logs (O4). |
| Linker caveat | Random-negative validation pairs stated | Not stated | **Missing** (O8). |
| Title and abstract say "representations" | Required | Title yes; abstract partly | Partly faithful (O8). |

No confirmatory test, estimand or decision rule is reported differently from v0.8. The fidelity problems are omissions (pre-registered secondary and sensitivity outputs not reported), one mislabelled secondary estimand, a factual error carried over from the prereg, and an undisclosed post-freeze deviation.

---

## 5. Verdict

**As is: major revision at JIIM.** It would not be accepted, and minor revision is not realistic. Rejection is a real risk on contribution grounds (O1): the only supported test has a small full-test-set effect (0.006 AUROC at 10%) that follows from near-zero detector recall, and the pre-registered main estimand (H3) was not supported.

**Unresolved MAJOR objections that should block submission:** O1 (framing and contribution), O2 (Cleanlab misinterpretation), O3 (untraceable and mislabelled numbers) and O4 (missing pre-registered outputs, undisclosed deviation, placeholder text). All four can be fixed from existing logged outputs and text changes. No new GPU run is required. Estimated effort is 2–4 working days, which fits the 31 Jan 2027 target.

**Recommended order:** (1) regenerate the results record from `results.json` so that every manuscript number is traceable, including the missing outputs; (2) fix O2 and O6 wording; (3) reframe the contribution (O1) and add the deviations paragraph; (4) moderate and minor items; (5) run another independent check of the numbers before submission.
