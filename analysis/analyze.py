"""Paper 3 confirmatory and secondary analysis (prereg v0.7 section 6). Reads only logged grid runs.

  python analysis/analyze.py --grid /workspace/p3/grid --cache-dir /workspace/p3/cache --dataset nih \
      --out analysis/out/nih [--stage grid] [--n-boot 2000] [--jobs 8]

Every estimate is built from saved per-run probabilities on the fixed test set T (and the external set), so
no model is retrained here. A cell estimate is the mean over seeds of the seed-paired difference
AUROC(cell, seed s) - AUROC(reference, seed s) on T. Its standard error combines the seed part
(SD of the per-seed differences / sqrt(k)) and the test-set part (SD of a patient/lesion-group bootstrap of
the seed mean, B = 2,000, the same group draw for every run so all comparisons are paired) in quadrature;
95% intervals and one-sided p-values use t with k - 1 degrees of freedom (prereg section 6). A hierarchical
percentile bootstrap (seeds and groups resampled) is reported alongside as a sensitivity analysis.

Decision rules (prereg v0.8, fixed before the grid; delta = 0.01 AUROC). Superseded v0.7 wording below is
replaced by: H1 over 10% and 25% only; H2 on the budget arm (SelfClean@budget1 vs hash@budget1, Type 3, 10%);
H3 with rate x budget fixed effects and an identifiability rule; H3b within-rate; Holm always over all six
tests; donor composition control and unexposed-subset control; no analysis until tiers 0-2 are complete.
v0.7 text, kept for the record:
  H1  hash baseline, Type 3: residual > 0 at each of 1, 5, 10, 25%. Intersection-union test: p_H1 is the
      largest of the four one-sided p-values; H1 holds if p_H1 (Holm-adjusted) < 0.05. Each cell is also
      classed by delta: 'inflation survives' (lower bound > delta), 'cleaning works' (upper bound < delta),
      'inconclusive'.
  H2  SelfClean vs hash baseline, Type 3 at 10%: D = residual(SelfClean) - residual(hash); one-sided
      p = P*(D >= 0); H2 holds if Holm-adjusted p < 0.05. Reported with 'materially less' if upper bound < -delta.
  H3  operating-curve arm (Type 3 at 10% and 25%, budgets 0.5/1/2 x k, six detectors + Cleanlab + random):
      residual = a + b * x, x = realised rate x (1 - recall) = retained leaks / |T|, OLS over cells.
      H3 holds if b > 0 with one-sided p = P*(b <= 0) (Holm-adjusted) < 0.05.
      H3b (secondary): across the calibrated Type 3 cells (rates > 0), Spearman correlation of residual with
      recall is more negative than with AP; bootstrap interval of rho(recall) - rho(AP).
  Holm over the six tests H1, H2, H3 x two datasets is applied by combine_holm() once both datasets are done.
  Null-result branch: a leakage type with uncleaned inflation at 25% whose upper bound < delta is 'no
      material inflation' and is excluded from H1-H3 for that type.
  Negative controls (TOST, +-delta, 90% interval): every detector's rate-0 cleaned run vs reference;
      Cleanlab vs random removal at the same budget.
  H5 (secondary): external AUROC difference (uncleaned Type 3 - reference) per rate; TOST +-delta.
  Key secondary estimands: exposed-subset residual (T restricted to the leaked groups of that
      type/rate/seed, reference evaluated on the same subset); size-adjusted residual (cleaned minus
      random_removal@detector); subgroup residuals (exploratory H4); calibration (ECE, Brier) differences;
      Jaccard overlap of flagged sets between detectors.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

DELTA = 0.01
ALPHA = 0.05
RATES = [0.01, 0.05, 0.10, 0.25]
H1_RATES = [0.10, 0.25]  # v0.8: confirmatory rates; 1% and 5% are descriptive (exposure too small, power_check.md)
BUDGET_SCORERS = ["hash_baseline", "phash_embedding", "selfclean", "fastdup", "cleanvision", "linker", "cleanlab",
                  "random"]
BUDGET_RATES = [0.10, 0.25]
BUDGET_MULTS = [0.5, 1.0, 2.0]
H2_CELLS = [(3, 0.10, "selfclean@budget1"), (3, 0.10, "hash_baseline@budget1")]
H3_MIN_RECALL_SPREAD = 0.10  # H3 identifiable if recall range across scorers >= 0.10 in at least half the strata
DONOR_RATES = [0.10, 0.25]
PRIMARY_LABELS = {"none", "hash_baseline", "selfclean", "random_removal@hash_baseline", "random_removal@selfclean"}
CAL_DETECTORS = ["hash_baseline", "phash_embedding", "selfclean", "fastdup", "cleanvision", "linker"]
SUB_MIN_POS = 20  # as in experiment.SUB_MIN_POS
EXT_MIN_POS = 20  # external labels/classes entering the H5 macro AUROC (fixed from labels only)


# ----------------------------------------------------------------------------------------------- loading
def load_runs(grid: Path, dataset: str, stage: str) -> pd.DataFrame:
    log = pd.read_csv(grid / "logs" / "run_log.csv", dtype=str, keep_default_na=False)
    log = log[(log["dataset"] == dataset) & (log["status"] == "success")]
    rows = []
    for r in log.itertuples():
        cfg = json.loads(r.config)
        if cfg.get("stage", "") != stage:
            continue
        m = json.loads(Path(r.metrics_path).read_text())
        c = cfg["condition"]
        probs = Path(m["test_probs_path"])
        rows.append({"run_id": r.run_id, "label": c["detector"], "leak_type": int(c["leak_type"]),
                     "rate": float(c["rate"]), "seed": int(c["seed"]), "probs": str(probs),
                     "run_dir": str(Path(r.metrics_path).parent), "prob_dir": str(probs.parent),
                     "record": m["condition_record"], "test_T_hash": m.get("test_T_hash", ""),
                     "reused_from": m.get("reused_from", "")})
    df = pd.DataFrame(rows)
    if len(df) and df.duplicated(["label", "leak_type", "rate", "seed"]).any():
        dup = df[df.duplicated(["label", "leak_type", "rate", "seed"], keep=False)]
        raise SystemExit(f"duplicate successful runs for a condition and seed:\n{dup[['run_id', 'label', 'seed']]}")
    return df


def cell_name(leak_type: int, rate: float, label: str) -> str:
    return f"t{leak_type}|r{rate:g}|{label}"


def test_frame(cache_dir: Path, grid: Path, dataset: str):
    from medimg_leakage.experiment import DATASETS, frame_sha, get_split, load_index

    df = load_index(cache_dir, dataset)
    parts, split_hash = get_split(df, dataset, grid / dataset)
    T = parts["test_T"]
    return T, frame_sha(T, [DATASETS[dataset]["image_col"], "group_id"]), split_hash


# -------------------------------------------------------------------------------- weighted bootstrap AUROC
class SortedScores:
    """One run x label: scores sorted once, so a weighted AUROC for many weight vectors costs O(n) each."""

    def __init__(self, y: np.ndarray, s: np.ndarray):
        keep = ~np.isnan(y)
        self.idx = np.nonzero(keep)[0]
        s, y = s[keep], y[keep]
        o = np.argsort(s, kind="stable")
        self.order = self.idx[o]
        self.y = y[o].astype(np.float32)
        ss = s[o]
        self.starts = np.r_[0, np.nonzero(np.diff(ss))[0] + 1]

    def auroc(self, W: np.ndarray) -> np.ndarray:
        """W: (b, n_images) weights. Weighted Mann-Whitney AUROC with mid-rank ties, one value per row."""
        w = W[:, self.order]
        pos, neg = w * self.y, w * (1 - self.y)
        pb, nb = np.add.reduceat(pos, self.starts, axis=1), np.add.reduceat(neg, self.starts, axis=1)
        below = np.cumsum(nb, axis=1) - nb
        P, N = pb.sum(1), nb.sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where((P > 0) & (N > 0), (pb * (below + 0.5 * nb)).sum(1) / (P * N), np.nan)


def macro_boot(Y: np.ndarray, S: np.ndarray, cols: list[int], W: np.ndarray, masks: dict[str, np.ndarray],
               chunk: int = 100, mask_cols: dict[str, list[int]] | None = None) -> dict[str, np.ndarray]:
    """Macro AUROC over a fixed label set for every resample (rows of W) and every mask. Row 0 of the
    result is the full-sample point estimate (unit weights)."""
    ss = {j: SortedScores(Y[:, j], S[:, j]) for j in cols}
    out = {}
    for name, mask in masks.items():
        # a subset (exposed groups, subgroup) uses the eligible labels with >= SUB_MIN_POS positives and
        # negatives inside it; the set is fixed by labels only, so cell and reference use the same set
        if mask_cols is not None and name in mask_cols:
            use = mask_cols[name]
        else:
            use = cols if mask.all() else subset_cols(Y, cols, mask)
        if not use:
            continue
        Wm = np.vstack([mask[None, :].astype(np.float32), W * mask[None, :]])
        vals = np.empty(len(Wm), np.float64)
        for c0 in range(0, len(Wm), chunk):
            vals[c0:c0 + chunk] = np.mean([ss[j].auroc(Wm[c0:c0 + chunk]) for j in use], axis=0)
        out[name] = vals
    return out


def subset_cols(Y: np.ndarray, cols: list[int], mask: np.ndarray) -> list[int]:
    Ym = Y[mask]
    return [j for j in cols if np.nansum(Ym[:, j]) >= SUB_MIN_POS and np.nansum(1 - Ym[:, j]) >= SUB_MIN_POS]


def calib_boot(Y: np.ndarray, S: np.ndarray, cols: list[int], W: np.ndarray, bins: int = 15) -> dict[str, np.ndarray]:
    """Mean ECE and mean Brier over the fixed label set, row 0 = point estimate."""
    Wf = np.vstack([np.ones((1, W.shape[1]), np.float32), W])
    tot = Wf.sum(1)
    ece, bri = np.zeros(len(Wf)), np.zeros(len(Wf))
    for j in cols:
        y, p = Y[:, j].astype(float), S[:, j].astype(float)
        b = np.minimum((p * bins).astype(int), bins - 1)
        D = np.zeros((len(p), bins))
        D[np.arange(len(p)), b] = y - p
        ece += np.abs(Wf @ D).sum(1) / tot
        bri += (Wf @ ((y - p) ** 2)) / tot
    return {"ece": ece / len(cols), "brier": bri / len(cols)}


_SHARED: dict = {}


def _init(Y, cols, W, mask_bank, mask_cols=None):
    _SHARED.update(Y=Y, cols=cols, W=W, masks=mask_bank, mask_cols=mask_cols or {})


def _job(args):
    """Worker: one run. Large arrays come from _SHARED (set once per process), not from the task."""
    run_id, probs_path, mask_names, with_calib = args
    Y, cols, W = _SHARED["Y"], _SHARED["cols"], _SHARED["W"]
    masks = {m: _SHARED["masks"][m] for m in mask_names}
    S = np.load(probs_path).astype(np.float32)
    out = macro_boot(Y, S, cols, W, masks, mask_cols=_SHARED["mask_cols"])
    if with_calib:
        out |= {f"calib:{k}": v for k, v in calib_boot(Y, S, cols, W).items()}
    return run_id, out


def group_weights(groups: np.ndarray, n_boot: int, seed: int) -> np.ndarray:
    """(n_boot, n_images) multiplicity weights from resampling groups with replacement."""
    u, inv = np.unique(groups, return_inverse=True)
    rng = np.random.default_rng(seed)
    M = np.stack([np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)) for _ in range(n_boot)])
    return M[:, inv].astype(np.float32)


# ------------------------------------------------------------------------------------------- estimands
class Est:
    """A seed-paired estimate: per-seed point values ps (k,), the test-set bootstrap of the seed mean with
    seeds fixed tb (B,), and the hierarchical (seeds and groups) bootstrap hb (B,)."""

    def __init__(self, seeds: list[int], ps: np.ndarray, tb: np.ndarray, hb: np.ndarray):
        self.seeds, self.ps, self.tb, self.hb = list(seeds), np.asarray(ps, float), np.asarray(tb, float), \
            np.asarray(hb, float)

    @staticmethod
    def linear(ests: list["Est"], w: np.ndarray) -> "Est":
        """sum_i w_i * est_i over common seeds (used for OLS slopes and paired differences)."""
        seeds = sorted(set.intersection(*[set(e.seeds) for e in ests]))
        if len(seeds) != len(ests[0].seeds) or any(len(e.seeds) != len(seeds) for e in ests):
            raise ValueError("linear combination needs the same seeds in every estimate")
        w = np.asarray(w, float)
        return Est(seeds, sum(wi * e.ps for wi, e in zip(w, ests)), sum(wi * e.tb for wi, e in zip(w, ests)),
                   sum(wi * e.hb for wi, e in zip(w, ests)))


class Estimator:
    """Per-run bootstrap vectors A[run][mask] (index 0 = point estimate) and the shared seed draws.

    Primary interval (prereg v0.6/v0.7 section 6): estimate = mean over k seeds of the seed-paired
    differences; SE = sqrt(SE_seed^2 + SE_T^2) with SE_seed = SD(per-seed differences) / sqrt(k) and SE_T the
    SD of the patient/lesion-group bootstrap of the seed mean (seeds fixed); t quantile with k - 1 degrees
    of freedom. The hierarchical percentile bootstrap (seeds and groups resampled) is reported alongside as a
    sensitivity analysis; it is anti-conservative for small k, which is why it is not primary."""

    def __init__(self, runs: pd.DataFrame, A: dict, n_boot: int, seed: int):
        self.runs, self.A, self.B = runs, A, n_boot
        rng = np.random.default_rng(seed + 1)
        self.seed_draw = {k: rng.integers(0, k, (n_boot, k)) for k in range(1, 11)}

    def runs_of(self, cell: str) -> pd.DataFrame:
        return self.runs[self.runs["cell"] == cell].sort_values("seed")

    def diff(self, cell: str, base: str, mask: str = "full", mask_b: str | None = None,
             seeds: list[int] | None = None) -> Est | None:
        """Seed-paired difference cell - base."""
        a, b = self.runs_of(cell), self.runs_of(base)
        common = sorted(set(a["seed"]) & set(b["seed"]))
        if seeds is not None:
            common = [s for s in common if s in seeds]
        if not common:
            return None
        ra, rb = a.set_index("seed").loc[common, "run_id"], b.set_index("seed").loc[common, "run_id"]
        mk = lambda rid, s, m: self.A[rid].get(m.format(seed=s)) if "{seed}" in m else self.A[rid].get(m)  # noqa: E731
        try:
            D = np.stack([mk(ra[s], s, mask) - mk(rb[s], s, mask_b or mask) for s in common])  # (k, B + 1)
        except TypeError:
            return None
        k = len(common)
        hb = D[self.seed_draw[k], np.arange(1, self.B + 1)[:, None]].mean(1)
        return Est(common, D[:, 0], D[:, 1:].mean(0), hb)

    @staticmethod
    def _se(e: Est) -> tuple[float, float, float, int]:
        k = len(e.ps)
        se_seed = float(np.std(e.ps, ddof=1) / np.sqrt(k)) if k > 1 else float("nan")
        se_t = float(np.nanstd(e.tb, ddof=1))
        return float(np.hypot(se_seed, se_t)), se_seed, se_t, k - 1

    @staticmethod
    def _ok(e: Est) -> bool:
        return np.isfinite(e.tb).mean() >= 0.9 and np.isfinite(e.ps).all() and len(e.ps) > 1

    @classmethod
    def summary(cls, e: Est, null: float = 0.0, side: str = "greater") -> dict:
        from scipy import stats

        est = float(np.mean(e.ps))
        if not cls._ok(e):
            return {"estimate": est, "lo": float("nan"), "hi": float("nan"), "p_one_sided": float("nan"),
                    "n_seeds": len(e.ps), "delta_class": "not estimable"}
        se, se_seed, se_t, df = cls._se(e)
        q95, q90 = stats.t.ppf(0.975, df), stats.t.ppf(0.95, df)
        if se == 0:  # identical training sets (reused run): the difference is exactly the estimate
            p = float((est <= null) if side == "greater" else (est >= null))
        else:
            tstat = (est - null) / se
            p = float(stats.t.sf(tstat, df) if side == "greater" else stats.t.cdf(tstat, df))
        hb = e.hb[np.isfinite(e.hb)]
        lo, hi = est - q95 * se, est + q95 * se
        return {"estimate": est, "lo": lo, "hi": hi, "lo90": est - q90 * se, "hi90": est + q90 * se,
                "bootstrap_resamples_used": int(np.isfinite(e.tb).sum()), "bootstrap_resamples": int(len(e.tb)),
                "se": se, "se_seed": se_seed, "se_T": se_t, "df": df, "p_one_sided": p, "n_seeds": len(e.ps),
                "hier_lo": float(np.quantile(hb, 0.025)), "hier_hi": float(np.quantile(hb, 0.975)),
                "delta_class": ("inflation survives" if lo > DELTA else "cleaning works" if hi < DELTA
                                else "inconclusive")}

    @classmethod
    def tost(cls, e: Est) -> dict:
        """Equivalence within +-delta: both one-sided t tests at 0.05, i.e. the 90% interval inside +-delta."""
        from scipy import stats

        est = float(np.mean(e.ps))
        if not cls._ok(e):
            return {"estimate": est, "lo90": float("nan"), "hi90": float("nan"), "p_tost": float("nan"),
                    "equivalent": False}
        se, _, _, df = cls._se(e)
        q90 = stats.t.ppf(0.95, df)
        if se == 0:
            p = 0.0 if abs(est) < DELTA else 1.0
        else:
            p = max(float(stats.t.sf((est + DELTA) / se, df)), float(stats.t.cdf((est - DELTA) / se, df)))
        return {"estimate": est, "lo90": est - q90 * se, "hi90": est + q90 * se, "se": se, "p_tost": p,
                "equivalent": bool(p < ALPHA)}


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    return float(np.corrcoef(rx, ry)[0, 1]) if len(x) > 2 else float("nan")


def holm(p: dict[str, float]) -> dict[str, float]:
    names = sorted(p, key=p.get)
    m, adj, run = len(names), {}, 0.0
    for i, n in enumerate(names):
        run = max(run, min(1.0, (m - i) * p[n]))
        adj[n] = run
    return adj


def jaccard_table(runs: pd.DataFrame) -> list[dict]:
    out = []
    cal = runs[runs["label"].isin(CAL_DETECTORS) & (runs["rate"] > 0)]
    for (t, r, s), g in cal.groupby(["leak_type", "rate", "seed"]):
        sets = {row.label: set(json.loads((Path(row.run_dir) / "cleaning.json").read_text())["flagged_keys"])
                for row in g.itertuples()}
        names = sorted(sets)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                u = sets[a] | sets[b]
                out.append({"leak_type": t, "rate": r, "seed": s, "a": a, "b": b,
                            "jaccard": len(sets[a] & sets[b]) / len(u) if u else float("nan"),
                            "n_a": len(sets[a]), "n_b": len(sets[b])})
    return out


# ------------------------------------------------------------------------------------------------ main
def required_cells() -> dict[str, int]:
    """Cells (and seed counts) that tiers 0-2 must have completed before ANY T-derived number is computed
    (prereg v0.8 section 6: no interim looks)."""
    req = {cell_name(0, 0.0, "none"): 10}
    req |= {cell_name(3, r, lab): 10 for r in RATES for lab in PRIMARY_LABELS}
    req |= {cell_name(4, r, "none"): 10 for r in DONOR_RATES}
    req |= {cell_name(*c): 10 for c in H2_CELLS}
    for d in BUDGET_SCORERS:
        for r in BUDGET_RATES:
            for m in BUDGET_MULTS:
                req.setdefault(cell_name(3, r, f"{d}@budget{m:g}"), 5)
    return req


def missing_required(runs: pd.DataFrame) -> list[str]:
    have = runs.groupby("cell")["seed"].apply(set).to_dict() if len(runs) else {}
    return sorted(c for c, k in required_cells().items() if not set(range(k)) <= have.get(c, set()))


def analyse(grid: Path, cache_dir: Path, dataset: str, stage: str = "grid", n_boot: int = 2000, seed: int = 20261108,
            jobs: int = 1, T: pd.DataFrame | None = None, external: tuple | None = None,
            allow_incomplete: bool = False) -> dict:
    from medimg_leakage.experiment import DATASETS, MIN_POS, frame_sha, targets
    from medimg_leakage.metrics import eligible_labels

    runs = load_runs(grid, dataset, stage)
    if not len(runs):
        raise SystemExit("no successful runs for this dataset and stage")
    if T is None:
        T, t_hash, split_hash = test_frame(cache_dir, grid, dataset)
    else:
        t_hash, split_hash = frame_sha(T, [DATASETS[dataset]["image_col"], "group_id"]), ""
    bad = runs[(runs["test_T_hash"] != "") & (runs["test_T_hash"] != t_hash)]
    if len(bad):
        raise SystemExit(f"{len(bad)} runs were evaluated on a different T")
    runs["cell"] = [cell_name(t, r, lab) for t, r, lab in zip(runs["leak_type"], runs["rate"], runs["label"])]
    missing = missing_required(runs)
    if missing and not allow_incomplete:
        raise SystemExit(f"{len(missing)} required cells are incomplete (tiers 0-2); no analysis before they finish: "
                         f"{missing[:5]}")
    if missing and stage == "grid":
        raise SystemExit("--allow-incomplete is not permitted for stage grid")
    Y = targets(T, dataset).astype(np.float32)
    cols = eligible_labels(Y, MIN_POS)
    W = group_weights(T["group_id"].to_numpy(), n_boot, seed)
    gid = T["group_id"].astype(str).to_numpy()

    # masks: full T; per (type, rate, seed) the exposed and the unexposed subset; subgroups (primary cells)
    exposed, unexposed = {}, {}
    for row in runs[runs["leak_type"].isin([1, 2, 3])].itertuples():
        if row.label.startswith("random_removal@"):
            continue
        lg = set(json.loads((Path(row.run_dir) / "cleaning.json").read_text())["leak_groups"])
        m = np.isin(gid, list(lg))
        exposed[f"exp:t{row.leak_type}|r{row.rate:g}|s{row.seed}"] = m
        unexposed[f"unexp:t{row.leak_type}|r{row.rate:g}|s{row.seed}"] = ~m
    # label set of a subset family is fixed per (type, rate): the labels that qualify in EVERY seed's subset
    mask_cols = {}
    for fam in (exposed, unexposed):
        by_rate: dict = {}
        for k, m in fam.items():
            by_rate.setdefault(k.rsplit("|s", 1)[0], []).append((k, subset_cols(Y, cols, m)))
        for items in by_rate.values():
            common = sorted(set.intersection(*[set(c) for _, c in items]))
            for k, _ in items:
                mask_cols[k] = common
    subs = {}
    for col in DATASETS[dataset]["subgroups"]:
        if col in T:
            vals = T[col].fillna("unknown").astype(str)  # NaN stays float under astype(str) in pandas
            for val in sorted(vals.unique()):
                subs[f"sub:{col}={val}"] = (vals == val).to_numpy()
    bank = {"full": np.ones(len(T), bool)} | exposed | unexposed | subs
    tasks = []
    for row in runs.itertuples():
        masks = ["full"]
        prim = (row.leak_type in (0, 3, 4) and row.label in PRIMARY_LABELS) or \
            (row.leak_type, row.rate, row.label) in H2_CELLS
        if prim:
            # only the subsets this run is compared on: its own (rate, seed), or for the reference and the
            # donor control every rate at their seed
            rates = RATES if row.leak_type in (0, 4) else [row.rate]
            mine = [f"{fam}:t3|r{r:g}|s{row.seed}" for r in rates for fam in ("exp", "unexp")]
            masks += [k for k in mine if k in bank] + list(subs)
        tasks.append((row.run_id, row.probs, masks, prim))
    A = {}
    if jobs > 1:
        with ProcessPoolExecutor(jobs, initializer=_init, initargs=(Y, cols, W, bank, mask_cols)) as ex:
            for rid, out in ex.map(_job, tasks, chunksize=1):
                A[rid] = out
    else:
        _init(Y, cols, W, bank, mask_cols)
        for t in tasks:
            rid, out = _job(t)
            A[rid] = out
    E = Estimator(runs, A, n_boot, seed)
    ref = cell_name(0, 0.0, "none")
    res: dict = {"dataset": dataset, "stage": stage, "n_boot": n_boot, "delta": DELTA, "split_hash": split_hash,
                 "test_T_hash": t_hash, "eligible_labels": [int(c) for c in cols],
                 "subset_label_sets": {k: v for k, v in mask_cols.items() if k.startswith("exp:t3")},
                 "runs_used": sorted(runs["run_id"]), "cells": {}}

    def realised(cell):
        rec = E.runs_of(cell)["record"]
        return float(np.mean([r["realised_rate"] for r in rec])) if len(rec) else float("nan")

    def det_mean(cell, key):
        rec = [r.get("detector", {}).get(key, np.nan) for r in E.runs_of(cell)["record"]]
        return float(np.nanmean(rec)) if rec and np.isfinite(rec).any() else float("nan")

    def has_seeds(cell, k):
        return set(range(k)) <= set(E.runs_of(cell)["seed"])

    # every cell vs reference
    for cell in sorted(runs["cell"].unique()):
        if cell == ref:
            continue
        d = E.diff(cell, ref)
        if d is None:
            continue
        r0 = E.runs_of(cell)
        res["cells"][cell] = {"vs_reference": E.summary(d), "seeds": sorted(r0["seed"].tolist()),
                              "run_ids": r0["run_id"].tolist(), "realised_rate": realised(cell),
                              "recall": det_mean(cell, "recall"), "precision": det_mean(cell, "precision"),
                              "ap": det_mean(cell, "ap"), "flagged": det_mean(cell, "flagged"),
                              "clean_removed": det_mean(cell, "clean_removed")}

    # null-result branch: interpretive only (v0.8); it no longer removes tests from the Holm family
    res["null_branch"] = {}
    for t in (1, 2, 3):
        c = res["cells"].get(cell_name(t, 0.25, "none"))
        res["null_branch"][f"type{t}"] = (None if c is None else {"upper": c["vs_reference"]["hi"],
                                          "no_material_inflation": bool(c["vs_reference"]["hi"] < DELTA)})

    # H1: intersection-union over the confirmatory rates (10%, 25%); 1% and 5% descriptive
    h1_cells = [cell_name(3, r, "hash_baseline") for r in H1_RATES]
    complete = has_seeds(ref, 10) and all(has_seeds(c, 10) for c in h1_cells)
    per = {f"{r:g}": res["cells"].get(c, {}).get("vs_reference") for r, c in zip(H1_RATES, h1_cells)}
    res["H1"] = {"rates": H1_RATES, "per_rate": per, "complete": complete,
                 "descriptive_rates": {f"{r:g}": res["cells"].get(cell_name(3, r, "hash_baseline"), {}).get("vs_reference")
                                       for r in RATES if r not in H1_RATES},
                 "p_iut": (max(v["p_one_sided"] for v in per.values()) if complete else None)}

    # H2: SelfClean@budget1 - hash@budget1, Type 3 at 10% (size-matched by construction)
    a2, b2 = (cell_name(*c) for c in H2_CELLS)
    d2 = E.diff(a2, b2) if has_seeds(a2, 10) and has_seeds(b2, 10) else None
    res["H2"] = {"cells": [a2, b2], "complete": d2 is not None}
    if d2 is not None:
        sm = E.summary(d2, side="less")
        sm.pop("delta_class")
        res["H2"] |= sm | {"materially_less": bool(sm["hi"] < -DELTA),
                           "recall": {c: res["cells"].get(c, {}).get("recall") for c in (a2, b2)}}
    res["H2_calibrated_descriptive"] = None
    dc = E.diff(cell_name(3, 0.10, "selfclean"), cell_name(3, 0.10, "hash_baseline"))
    if dc is not None:
        res["H2_calibrated_descriptive"] = E.summary(dc, side="less")

    # H3: operating curve with rate x budget fixed effects; b identified from detector differences only
    oc_all = [cell_name(3, r, f"{d}@budget{m:g}") for d in BUDGET_SCORERS for r in BUDGET_RATES for m in BUDGET_MULTS]
    present = [c for c in oc_all if c in res["cells"] and has_seeds(c, 5)]
    res["H3"] = {"cells_expected": len(oc_all), "cells_complete": len(present), "complete": len(present) == len(oc_all)}
    if res["H3"]["complete"]:
        ests = [E.diff(c, ref, seeds=list(range(5))) for c in oc_all]
        x = np.array([res["cells"][c]["realised_rate"] * (1 - res["cells"][c]["recall"]) for c in oc_all])
        strata = [c.split("|")[1] + "|" + c.rsplit("@budget", 1)[1] for c in oc_all]
        levels = sorted(set(strata))
        X = np.c_[x, np.stack([[s_ == lv for lv in levels] for s_ in strata]).astype(float)]
        L = np.linalg.pinv(X)
        spread = {lv: float(np.ptp([res["cells"][c]["recall"] for c, s_ in zip(oc_all, strata) if s_ == lv]))
                  for lv in levels}
        identifiable = sum(v >= H3_MIN_RECALL_SPREAD for v in spread.values()) >= len(levels) / 2
        slope = E.summary(Est.linear(ests, L[0]))
        res["H3"] |= {"x_retained_fraction": x.tolist(), "strata": levels, "recall_spread": spread,
                      "identifiable": bool(identifiable), "slope": slope,
                      "p_one_sided": slope["p_one_sided"] if identifiable else 1.0}
        # sensitivity: pooled model without fixed effects (v0.7 form), not used for the decision
        Lp = np.linalg.pinv(np.c_[np.ones_like(x), x])
        res["H3"]["pooled_slope_sensitivity"] = E.summary(Est.linear(ests, Lp[1]))
    # H3b (secondary): within-rate Spearman of residual with recall vs with AP, averaged over rates
    by_rate = {r: [cell_name(3, r, d) for d in CAL_DETECTORS if cell_name(3, r, d) in res["cells"]] for r in RATES}
    by_rate = {r: cs for r, cs in by_rate.items() if len(cs) >= 4}
    if by_rate:
        diffs, pts = [], []
        for r, cs in by_rate.items():
            ests = [E.diff(c, ref) for c in cs]
            pt = np.array([e.ps.mean() for e in ests])
            Hb = np.stack([e.hb for e in ests])
            rec = np.array([res["cells"][c]["recall"] for c in cs])
            ap = np.array([res["cells"][c]["ap"] for c in cs])
            pts.append(spearman(rec, pt) - spearman(ap, pt))
            diffs.append([spearman(rec, Hb[:, i]) - spearman(ap, Hb[:, i]) for i in range(Hb.shape[1])])
        d = np.nanmean(np.array(diffs, float), axis=0)
        res["H3b"] = {"rates": list(by_rate), "diff_point": float(np.nanmean(pts)),
                      "diff_lo": float(np.nanquantile(d, 0.025)), "diff_hi": float(np.nanquantile(d, 0.975)),
                      "p_one_sided": float(max(np.mean(d >= 0), 1 / (len(d) + 1)))}

    # negative controls (TOST)
    res["controls"] = {"rate0": {}, "cleanlab_vs_random": {}, "donor_vs_reference": {}, "unexposed": {}}
    for d in CAL_DETECTORS:
        v = E.diff(cell_name(3, 0.0, d), ref)
        if v is not None:
            res["controls"]["rate0"][d] = E.tost(v)
    for r in BUDGET_RATES:
        for m in BUDGET_MULTS:
            v = E.diff(cell_name(3, r, f"cleanlab@budget{m:g}"), cell_name(3, r, f"random@budget{m:g}"))
            if v is not None:
                res["controls"]["cleanlab_vs_random"][f"r{r:g}|m{m:g}"] = E.tost(v)

    # key secondary: exposed / unexposed subsets, composition-adjusted, size-adjusted, subgroups, calibration
    res["exposed"], res["size_adjusted"], res["subgroups"], res["calibration"], res["composition_adjusted"] = \
        {}, {}, {}, {}, {}
    for r in RATES:
        for lab in ("none", "hash_baseline", "selfclean"):
            c = cell_name(3, r, lab)
            if c not in res["cells"]:
                continue
            v = E.diff(c, ref, mask=f"exp:t3|r{r:g}|s{{seed}}")
            if v is not None:
                res["exposed"][c] = E.summary(v) | {"exposure_fraction": float(np.mean(
                    [rr["exposure_fraction"] for rr in E.runs_of(c)["record"]])),
                    "labels_used": mask_cols.get(f"exp:t3|r{r:g}|s0", [])}
            v = E.diff(c, ref, mask=f"unexp:t3|r{r:g}|s{{seed}}")
            if v is not None:
                res["controls"]["unexposed"][c] = E.tost(v)  # should be ~0: no leaked group in this subset
            for k in subs:
                v = E.diff(c, ref, mask=k)
                if v is not None:
                    res["subgroups"].setdefault(c, {})[k] = E.summary(v)
            for k in ("calib:ece", "calib:brier"):
                v = E.diff(c, ref, mask=k)
                if v is not None:
                    res["calibration"].setdefault(c, {})[k.split(":")[1]] = E.summary(v)
        for lab in ("hash_baseline", "selfclean"):
            v = E.diff(cell_name(3, r, lab), cell_name(3, r, f"random_removal@{lab}"))
            if v is not None:
                res["size_adjusted"][cell_name(3, r, lab)] = E.summary(v)
    for r in DONOR_RATES:
        v = E.diff(cell_name(4, r, "none"), ref)
        if v is not None:
            res["controls"]["donor_vs_reference"][f"{r:g}"] = E.tost(v) | {"interval95": E.summary(v)}
        for lab in ("none", "hash_baseline"):
            v = E.diff(cell_name(3, r, lab), cell_name(4, r, "none"))
            if v is not None:
                res["composition_adjusted"][cell_name(3, r, lab)] = E.summary(v)
    res["jaccard"] = jaccard_table(runs)

    # H5 (secondary): external, uncleaned Type 3 vs reference (TOST; failure to show equivalence = inconclusive)
    if external is not None:
        res["H5"] = external_h5(runs, external, dataset, n_boot, seed, E)
    return res


def external_h5(runs: pd.DataFrame, external: tuple, dataset: str, n_boot: int, seed: int, E: Estimator) -> dict:
    """external = (name, frame). Uses each run's saved <name>_probs.npy (same checkpoint as on T)."""
    from medimg_leakage.data import CHEXPERT_TO_NIH, HAM_DX, NIH_LABELS, PAD_TO_HAM
    from medimg_leakage.experiment import DATASETS

    name, frame = external
    if DATASETS[dataset]["multilabel"]:
        labs = list(CHEXPERT_TO_NIH.values())
        Y = frame[labs].to_numpy(dtype=float)  # U-Ignore: uncertain labels are NaN
        sel = [NIH_LABELS.index(lab) for lab in labs]
    else:
        classes = [HAM_DX.index(dx) for dx in PAD_TO_HAM.values()]
        lab = frame["label"].to_numpy()
        Y = np.where(lab[:, None] >= 0, (lab[:, None] == np.array(classes)[None, :]).astype(float), np.nan)
        sel = classes
    cols = [j for j in range(Y.shape[1]) if np.nansum(Y[:, j]) >= EXT_MIN_POS and np.nansum(1 - Y[:, j]) >= EXT_MIN_POS]
    W = group_weights(frame["group_id"].to_numpy(), n_boot, seed + 5)
    keep = runs[(runs["label"] == "none") & runs["leak_type"].isin([0, 3])]
    A = {}
    for row in keep.itertuples():
        p = Path(row.prob_dir) / f"{name}_probs.npy"
        if p.is_file():
            S = np.load(p)[:, sel].astype(np.float32)
            A[row.run_id] = macro_boot(Y, S, cols, W, {"full": np.ones(len(frame), bool)})  # small set: in-process
    E2 = Estimator(keep[keep["run_id"].isin(A)], A, n_boot, seed)
    out = {"external": name, "labels_used": [int(c) for c in cols], "per_rate": {}}
    for r in RATES:
        v = E2.diff(cell_name(3, r, "none"), cell_name(0, 0.0, "none"))
        if v is not None:
            out["per_rate"][f"{r:g}"] = E2.tost(v) | {"interval95": E2.summary(v)}
    return out


def combine_holm(results: list[dict]) -> dict:
    """Holm over the six confirmatory tests (H1, H2, H3 x two datasets), always all six (v0.8). A test that is
    not identifiable (H3) enters with p = 1. An incomplete test stops the analysis (see analyse)."""
    p = {}
    for r in results:
        ds = r["dataset"]
        for h, key in (("H1", "p_iut"), ("H2", "p_one_sided"), ("H3", "p_one_sided")):
            v = (r.get(h) or {}).get(key)
            if v is None:
                raise SystemExit(f"{ds}:{h} is incomplete; the confirmatory family cannot be tested")
            p[f"{ds}:{h}"] = float(v)
    adj = holm(p)
    return {"raw": p, "holm": adj, "supported": {k: v < ALPHA for k, v in adj.items()}, "alpha": ALPHA}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", required=True)
    ap.add_argument("--cache-dir", required=True)
    ap.add_argument("--dataset", choices=["nih", "ham"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stage", default="grid")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--combine", nargs="*", help="results.json files of both datasets: write holm.json only")
    ap.add_argument("--allow-incomplete", action="store_true", help="gridtest/smoke only")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.combine:
        res = combine_holm([json.loads(Path(f).read_text()) for f in a.combine])
        (out / "holm.json").write_text(json.dumps(res, indent=2))
        print("HOLM", json.dumps(res))
        return
    from medimg_leakage.experiment import DATASETS
    name = DATASETS[a.dataset]["external"]
    idx = Path(a.cache_dir) / f"{name}_224_index.csv"
    external = (name, pd.read_csv(idx)) if idx.is_file() else None
    res = analyse(Path(a.grid), Path(a.cache_dir), a.dataset, a.stage, a.n_boot, jobs=a.jobs, external=external,
                  allow_incomplete=a.allow_incomplete)
    res["analysis_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (out / "results.json").write_text(json.dumps(res, indent=2, default=float))
    rows = [{"cell": c, **{k: v for k, v in info["vs_reference"].items()}, "recall": info["recall"],
             "precision": info["precision"], "ap": info["ap"], "flagged": info["flagged"],
             "realised_rate": info["realised_rate"], "n_seeds": len(info["seeds"]),
             "run_ids": " ".join(info["run_ids"])} for c, info in res["cells"].items()]
    pd.DataFrame(rows).to_csv(out / "cells.csv", index=False)
    print("ANALYSIS", a.dataset, len(res["cells"]), "cells;", "H1 p_iut", res["H1"]["p_iut"],
          "H2 p", res["H2"].get("p_one_sided"), "H3 p", res["H3"].get("p_one_sided"))


if __name__ == "__main__":
    main()
