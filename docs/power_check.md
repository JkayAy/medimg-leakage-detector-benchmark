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
| 0.002 | 0.5 | 0.002 | 0.0045 | 0.99 | 0.0042 | 1.00 |
| 0.002 | 0.5 | 0.004 | 0.0060 | 0.90 | 0.0048 | 0.98 |
| 0.002 | 0.5 | 0.006 | 0.0078 | 0.68 | 0.0057 | 0.93 |
| 0.002 | 0.5 | 0.008 | 0.0098 | 0.50 | 0.0068 | 0.82 |
| 0.002 | 0.5 | 0.010 | 0.0121 | 0.35 | 0.0079 | 0.69 |
| 0.002 | 0.0 | 0.006 | 0.0104 | 0.46 | 0.0070 | 0.79 |
| 0.004 | 0.5 | 0.006 | 0.0104 | 0.45 | 0.0089 | 0.60 |
| 0.004 | 0.5 | 0.010 | 0.0138 | 0.27 | 0.0105 | 0.46 |

With true inflation of 0.03, "survives" is called with probability at least 0.80 in every setting with k = 10. With k = 5 it falls to 0.57 in the worst setting.

H1's weaker test (residual inflation > 0) is poorly powered for small effects. For I = 0.005 its power is 0.07–0.65 across the grid.

## What this means

1. **Seed noise.** With 5 seeds, a decisive call against delta = 0.01 is likely (≥ 0.8) only if seed SD is about 0.004 or less and the test-set term is small.
2. **Test-set term.** Seeds cannot reduce the test-set term. If it is about 0.004 (more likely on HAM10000, whose T is about 10 times smaller than NIH's), many HAM10000 cells will be inconclusive at any feasible seed count. The paper must report that honestly; the pre-registration already treats inconclusive as a reportable outcome.
3. **Ten seeds for the primary cells.** Doubling to 10 seeds for the cells behind H1 and H2 raises the decisive probability most where seed noise dominates. The primary cells are the reference, plus Type 3 at each non-zero rate with no cleaning, the hash baseline and SelfClean: 13 conditions per dataset. Estimated extra cost: 65 NIH runs at 11–17 min plus 65 HAM10000 runs at about 1 min, so about 13–20 GPU h, or about USD 10–15. **Author decision.**
4. **Delta stays at 0.01.** It is a substantive choice, already decided, and is not changed for power.
