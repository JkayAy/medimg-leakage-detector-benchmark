# Power check (pilot-free), Paper 3

11 Nov 2026. Script: `scripts/power_sim.py` (seed 20261111, 20,000 simulations per setting). Full output: `docs/power_check.json`.

**No test-set numbers are used.** The noise levels are a grid of assumptions. The dry-run numbers (section 5.6 of the pre-registration) were deliberately not used to set them.

## Model

For each cell and seed s = 1..k, the paired difference is (AUROC with cleaned training set) − (AUROC reference) on the fixed test set T.

| Term | Meaning |
|---|---|
| I | True residual inflation |
| sigma_seed | Training-seed SD of a single run's AUROC |
| rho | Correlation between two conditions run with the same seed (same initialisation and data order) |
| sigma_T | SD of the part of the test-set sampling error that does not cancel in a paired difference on the same T |

The estimate is the mean of the k paired differences. Its 95% interval uses t with k−1 degrees of freedom for the seed part and adds the test-set part in quadrature.

Decisions use delta = 0.01 (pre-registration section 6):
- **"survives"**: the lower bound is above delta;
- **"works"**: the upper bound is below delta;
- **inconclusive** otherwise.

## Results (probability of a decisive call)

The two decisive cases mirror each other: true I = 0 ("works") and I = 0.02 ("survives"). Each equals I = delta ± delta, so the two probabilities are equal.

| sigma_T | rho | sigma_seed | k = 5: median half-width | k = 5: P(decisive) | k = 10: median half-width | k = 10: P(decisive) |
|---|---|---|---|---|---|---|
| 0.002 | 0.5 | 0.002 | 0.0060 | 0.96 | 0.0047 | 0.99 |
| 0.002 | 0.5 | 0.004 | 0.0072 | 0.82 | 0.0053 | 0.97 |
| 0.002 | 0.5 | 0.006 | 0.0088 | 0.60 | 0.0061 | 0.91 |
| 0.002 | 0.5 | 0.008 | 0.0106 | 0.43 | 0.0071 | 0.79 |
| 0.002 | 0.5 | 0.010 | 0.0127 | 0.31 | 0.0082 | 0.66 |
| 0.002 | 0.0 | 0.006 | 0.0112 | 0.40 | 0.0074 | 0.76 |
| 0.004 | 0.5 | 0.006 | 0.0130 | 0.26 | 0.0099 | 0.50 |
| 0.004 | 0.5 | 0.010 | 0.0159 | 0.17 | 0.0114 | 0.39 |

With true inflation of 0.03, "survives" is called with probability at least 0.85 in every setting with k = 10. With k = 5 it falls to 0.50 in the worst setting.

The test of residual inflation > 0 is poorly powered for small effects: for I = 0.005 its power is 0.04–0.55 across the grid, and for I = 0.01 it is 0.12–0.99.

**v2 (11 Nov 2026, after hostile review 2).** v1 of this check applied the t quantile only to the seed part of the interval and 1.96 to the test-set part, which overstated power, most at k = 5. The script now uses the interval of `analysis/analyze.py` exactly, t(k − 1) × sqrt(SE_seed² + sigma_T²); all numbers above are from v2.

**Exposure scaling (split counts only, no results).** Full-T inflation is roughly the exposure fraction times the effect on exposed groups. Upper bounds on the exposure fraction, from the fixed split (one leaked group per injected image, capped by the number of pool groups): NIH 2.1% at 1%, about 21% at 10% (1,277 images over at most 2,605 pool groups), 42% at 25%; HAM10000 1.1% at 1%, 10.8% at 10%, 26% at 25%. At 1% and 5% even a large exposed-group effect gives full-T inflation of the order of 0.005, which this design cannot separate from 0. This is why prereg v0.8 restricts H1 to 10% and 25% and reports 1% and 5% descriptively.

## What this means

1. **Seed noise.** With 5 seeds, a decisive call against delta = 0.01 is likely (≥ 0.8) only if seed SD is about 0.004 or less and the test-set term is small.
2. **Test-set term.** Seeds cannot reduce the test-set term. If it is about 0.004 (more likely on HAM10000, whose T is about 10 times smaller than NIH's), many HAM10000 cells will be inconclusive at any feasible seed count. The paper must report that honestly; the pre-registration already treats inconclusive as a reportable outcome.
3. **Ten seeds for the primary cells.** Doubling to 10 seeds for the cells behind H1 and H2 raises the decisive probability most where seed noise dominates. The primary cells are the reference, plus Type 3 at each non-zero rate with no cleaning, the hash baseline and SelfClean: 13 conditions per dataset. Estimated extra cost: 65 NIH runs at 11–17 min plus 65 HAM10000 runs at about 1 min, so about 13–20 GPU h, or about USD 10–15. **Author decision.**
4. **Delta stays at 0.01.** It is a substantive choice, already decided, and is not changed for power.
