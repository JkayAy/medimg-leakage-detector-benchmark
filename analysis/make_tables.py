"""Build every results table of the Paper 3 manuscript and supplement from the logged outputs.

  python analysis/make_tables.py --root analysis/out/final --out analysis/out/final/tables.md

Inputs (copied unchanged from the project volume, bundle SHA-256 recorded in analysis/out/final_results.md):
  {ham,nih}/results.json, {ham,nih}/cells.csv  output of analysis/analyze.py (commit 013040d) on the complete grid
  holm.json                                     Holm correction over the six confirmatory tests
  runs.csv                                      per-run metrics extracted from the run log (descriptive only)
  {ham,nih}/thresholds/*.json, split_counts.json, linker_emb.json
No test is computed here; the script only formats numbers and takes seed means of logged per-run values.
Rounding: half away from zero, to the stated number of decimals.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics as st
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DS = {"ham": "HAM10000", "nih": "NIH ChestX-ray14"}
DET = ["hash_baseline", "phash_embedding", "selfclean", "fastdup", "cleanvision", "linker"]
DET_NAME = {"hash_baseline": "Hash baseline", "phash_embedding": "pHash + ImageNet features",
            "selfclean": "SelfClean representation", "fastdup": "fastdup representation",
            "cleanvision": "CleanVision", "linker": "Siamese patient linker", "cleanlab": "Cleanlab (label issues)",
            "random": "Random removal"}
RATES = ["0.01", "0.05", "0.1", "0.25"]


def r(x, d=3):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    q = Decimal(str(x)).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
    s = f"{q:.{d}f}"
    return "0." + "0" * d if s in ("-0." + "0" * d,) else s


def ci(e, d=3, key=("lo", "hi")):
    if not e:
        return "n/a"
    return f"{r(e['estimate'], d)} ({r(e[key[0]], d)} to {r(e[key[1]], d)})"


def p(x):
    return "n/a" if x is None else (r(x, 3) if x >= 0.001 else "<0.001")


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out) + "\n"


def manuscript_values(R, runs, root) -> str:
    """Every number printed in the manuscript, rounded once from the logged value at the printed precision."""
    o = ["## M. Manuscript values (each rounded once from the logged value, at the precision printed in the paper)\n"]
    def e3(e, d=3):
        return f"{r(e['estimate'], d)} ({r(e['lo'], d)} to {r(e['hi'], d)})"
    rows = []
    lab = {"1": "1 exact copy", "2": "2 perturbed copy", "3": "3 same lesion/patient", "4": "4 donor control"}
    for t, rts in (("1", ("0.1", "0.25")), ("2", ("0.1", "0.25")), ("3", RATES), ("4", ("0.1", "0.25"))):
        for rt in rts:
            row = [lab[t], f"{float(rt):.0%}"]
            for d in DS:
                k = f"t{t}|r{rt}|none"
                xs = [float(x["exposure_fraction"]) for x in runs if x["dataset"] == d and x["leak_type"] == t and x["rate"] == rt
                      and x["detector"] == "none" and "calibrated" in x["note"] and x["exposure_fraction"]]
                row += [r(st.mean(xs), 3) if xs else "n/a", e3(R[d]["cells"][k]["vs_reference"])]
            rows.append(row)
    o.append("**Table 1 (manuscript).**\n")
    o.append(table(["Type", "Rate", "HAM10000 exposure", "HAM10000 inflation", "NIH exposure", "NIH inflation"], rows))
    rows = []
    for det in DET:
        row = [DET_NAME[det]]
        for d in DS:
            C = R[d]["cells"]
            row += [" / ".join(r(C[f"t3|r{rt}|{det}"]["recall"], 2) for rt in RATES), r(C[f"t3|r0.1|{det}"]["ap"], 2),
                    r(C[f"t3|r0.1|{det}@budget1"]["recall"], 2)]
        rows.append(row)
    o.append("**Table 2 (manuscript).**\n")
    o.append(table(["Detector", "HAM10000 recall", "HAM AP", "HAM recall at 1 × k", "NIH recall", "NIH AP", "NIH recall at 1 × k"], rows))
    v = {}
    for d in DS:
        res, C = R[d], R[d]["cells"]
        D = d
        for rt in ("0.1", "0.25"):
            v[f"{D} H1 {rt} (4 dp)"] = e3(res["H1"]["per_rate"][rt], 4)
            v[f"{D} H1 {rt} hier (4 dp)"] = f"{r(res['H1']['per_rate'][rt]['hier_lo'], 4)} to {r(res['H1']['per_rate'][rt]['hier_hi'], 4)}"
        for rt in ("0.01", "0.05"):
            v[f"{D} H1 descriptive {rt}"] = r(res["H1"]["descriptive_rates"][rt]["estimate"])
        v[f"{D} H1 10% upper (5 dp)"] = r(res["H1"]["per_rate"]["0.1"]["hi"], 5)
        v[f"{D} H1 p_iut"] = r(res["H1"]["p_iut"], 3)
        v[f"{D} H2"] = e3(res["H2"]) + f", p = {r(res['H2']['p_one_sided'], 3)}"
        v[f"{D} H2 recall SelfClean/hash at 1k"] = f"{r(C['t3|r0.1|selfclean@budget1']['recall'])} / {r(C['t3|r0.1|hash_baseline@budget1']['recall'])}"
        v[f"{D} H2 calibrated descriptive"] = r(res["H2_calibrated_descriptive"]["estimate"])
        sl = res["H3"]["slope"]; po = res["H3"]["pooled_slope_sensitivity"]
        v[f"{D} H3 slope"] = e3(sl) + f", p = {r(sl['p_one_sided'], 3)}"
        if "hier_lo" in sl:
            v[f"{D} H3 slope hier"] = f"{r(sl['hier_lo'])} to {r(sl['hier_hi'])}"
        v[f"{D} H3 pooled"] = e3(po)
        sp = res["H3"]["recall_spread"].values()
        v[f"{D} H3 recall spread range"] = f"{r(min(sp), 2)} to {r(max(sp), 2)}"
        h = res["H3b"]
        v[f"{D} H3b"] = f"{r(h['diff_point'], 2)} ({r(h['diff_lo'], 2)} to {r(h['diff_hi'], 2)}), p = {r(h['p_one_sided'], 2)}"
        for k, e in res["exposed"].items():
            v[f"{D} exposed {k}"] = e3(e) + f"; exposure {r(e.get('exposure_fraction'), 3)}; labels {e.get('labels_used')}"
        for k, e in res["size_adjusted"].items():
            v[f"{D} size-adjusted {k}"] = e3(e)
        for k, e in res["composition_adjusted"].items():
            v[f"{D} composition-adjusted {k}"] = e3(e)
        for rt in ("0.1", "0.25"):
            for m in ("0.5", "1", "2"):
                for det in ("cleanlab", "random"):
                    v[f"{D} {det}@{m}k {rt} vs reference"] = e3(C[f"t3|r{rt}|{det}@budget{m}"]["vs_reference"])
        for k, e in res["controls"]["cleanlab_vs_random"].items():
            v[f"{D} cleanlab−random {k} equivalent"] = "yes" if e["equivalent"] else "no"
        for k, e in res["calibration"].items():
            if k in ("t3|r0.1|hash_baseline", "t3|r0.25|hash_baseline", "t3|r0.25|none"):
                v[f"{D} calibration {k}"] = "ECE " + e3(e["ece"], 4) + "; Brier " + e3(e["brier"], 4)
        for det in ("hash_baseline", "selfclean"):
            for t in ("1", "2"):
                v[f"{D} Type {t} recall {det} (1/5/10/25%)"] = " / ".join(r(C[f"t{t}|r{rt}|{det}"]["recall"], 2) for rt in RATES)
        for det in DET + ["fastdup@default"]:
            c = C[f"t3|r0.1|{det}"]
            v[f"{D} T3 10% {det} precision/flagged/clean"] = f"{r(c['precision'], 2)} / {r(c['flagged'], 1)} / {r(c['clean_removed'], 1)}"
        for rt in ("0.1", "0.25"):
            v[f"{D} T3 {rt} max recall at 1k (excl. linker)"] = r(max(C[f"t3|r{rt}|{x}@budget1"]["recall"] for x in DET if x != "linker"), 2)
            v[f"{D} T3 {rt} max AP (excl. linker)"] = r(max(C[f"t3|r{rt}|{x}"]["ap"] for x in DET if x != "linker"), 2)
            v[f"{D} T3 {rt} linker recall cal / 1k / AP"] = f"{r(C[f't3|r{rt}|linker']['recall'], 2)} / {r(C[f't3|r{rt}|linker@budget1']['recall'], 2)} / {r(C[f't3|r{rt}|linker']['ap'], 2)}"
            unc = C[f"t3|r{rt}|none"]["vs_reference"]["estimate"]
            v[f"{D} retained fraction hash {rt}"] = r(C[f"t3|r{rt}|hash_baseline"]["vs_reference"]["estimate"] / unc, 2)
        mx = max(abs(e["hi90"]) if abs(e["hi90"]) > abs(e["lo90"]) else abs(e["lo90"]) for e in res["H5"]["per_rate"].values())
        v[f"{D} H5 max |90% bound|"] = r(mx, 3)
        jac = {}
        for j in res["jaccard"]:
            if j["leak_type"] == 3 and j["jaccard"] == j["jaccard"]:
                jac.setdefault((j["rate"], j["a"], j["b"]), []).append(j["jaccard"])
        hashlike = {"hash_baseline", "phash_embedding", "cleanvision"}
        other = [st.mean(x) for (rt, a_, b_), x in jac.items() if not (a_ in hashlike and b_ in hashlike)]
        v[f"{D} Jaccard max (pairs not both hash-type)"] = r(max(other), 2)
        hh = [st.mean(x) for (rt, a_, b_), x in jac.items() if a_ in hashlike and b_ in hashlike]
        v[f"{D} Jaccard hash-type pairs (min–max)"] = f"{r(min(hh), 2)}–{r(max(hh), 2)}" if hh else "n/a"
        mexp = [float(x["exposure_fraction"]) for x in runs if x["dataset"] == d and x["leak_type"] == "3" and x["detector"] == "none"
                and "calibrated" in x["note"] and x["exposure_fraction"]]
    o.append(table(["Quantity", "Value"], [[k, val] for k, val in v.items()]))
    return "\n".join(o)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="analysis/out/final")
    ap.add_argument("--out", default="analysis/out/final/tables.md")
    a = ap.parse_args()
    root = Path(a.root)
    R = {d: json.loads((root / d / "results.json").read_text()) for d in DS}
    holm = json.loads((root / "holm.json").read_text())
    runs = list(csv.DictReader(open(root / "runs.csv")))
    o = ["# Paper 3 results tables (generated by analysis/make_tables.py; do not edit by hand)\n",
         "Estimates are macro AUROC differences on T (cleaned or leaky minus reference), mean of seed-paired differences; "
         "95% CI from t(k−1) with seed and patient/lesion-bootstrap standard errors in quadrature (B = 2000). "
         "'hier' = hierarchical percentile bootstrap (sensitivity). One-sided p-values for H1–H3; CIs are two-sided. δ = 0.01.\n"]

    # S1 runs and reference
    rows = []
    for d in DS:
        dr = [x for x in runs if x["dataset"] == d]
        ref = sorted([x for x in dr if x["rate"] == "0.0" and x["detector"] == "none"], key=lambda x: x["run_id"])
        f = lambda k: [float(x[k]) for x in ref if x[k] not in ("", None)]
        sc = json.loads((root / d / "split_counts.json").read_text())
        le = json.loads((root / d / "linker_emb.json").read_text())
        best = max(le["history"], key=lambda h: h["val_verification_auroc"])
        def mr(k):
            v = f(k)
            return f"{r(st.mean(v))} ({r(min(v))}–{r(max(v))})" if v else "n/a"
        rows.append([DS[d], len(dr), sum(int(x["reused"]) for x in dr), f"{ref[0]['run_id']} … {ref[-1]['run_id']}",
                     sc["test_T"], sc["groups"]["test"], sc["test_P"], sc["train"], sc["train_excluded"], sc["val"], sc["calib_T"], sc["calib_P"],
                     mr("T_macro"), mr("T_all"), mr("ext_primary"), mr("ext_s1"), mr("ext_s2") if d == "nih" else "–",
                     r(st.mean(f("ece"))), r(st.mean(f("brier"))), r(st.mean(f("slope")), 2), r(st.mean(f("intercept")), 2),
                     f"{r(best['val_verification_auroc'], 4)} (epoch {best['epoch']})"])
    o.append("## S1. Runs, partitions and reference models (10 seeds, mean and range)\n")
    head = ["Dataset", "Runs", "Reused", "Reference run IDs", "T images", "T groups", "P images", "Train",
            "Train excluded", "Validation", "Calib-T", "Calib-P", "Reference macro AUROC (eligible)", "Macro AUROC (all labels)",
            "External primary", "External sens. 1", "External sens. 2", "ECE", "Brier", "Cal. slope",
            "Cal. intercept", "Linker val. verification AUROC"]
    o.append(table(["Quantity"] + [row[0] for row in rows], [[h] + [row[i] for row in rows] for i, h in enumerate(head) if i > 0]))
    o.append("External primary: PAD-UFES-20 (SCC excluded) / CheXpert U-Ignore. Sens. 1: PAD SCC→akiec / CheXpert U-Ones. "
             "Sens. 2: CheXpert U-Zeros. Linker validation pairs use random different-group negatives (easy-case check).\n")

    # S2 thresholds
    rows = []
    for d in DS:
        for det in DET:
            t = json.loads((root / d / "thresholds" / f"{det}.json").read_text())
            rows.append([DS[d], DET_NAME[det], r(t["threshold"], 5), r(t["precision"]), r(t["recall"]),
                         r(t.get("calib_ap")), t["flagged"], "yes" if t.get("flag") else "no"])
    o.append("## S2. Calibrated thresholds (calibration partition, Types 1–3 at 10%, rule: max recall at precision ≥ 0.9)\n")
    o.append(table(["Dataset", "Detector", "Threshold", "Calib. precision", "Calib. recall", "Calib. AP", "Flagged",
                    "Precision 0.9 not reached"], rows))

    # S3 confirmatory
    rows = []
    for d in DS:
        res = R[d]
        for rt in ("0.1", "0.25"):
            e = res["H1"]["per_rate"][rt]
            rows.append([DS[d], f"H1 hash, Type 3 {float(rt):.0%}", ci(e, 4), ci(e, 4, ("hier_lo", "hier_hi")),
                         p(e["p_one_sided"]), e["delta_class"], e.get("bootstrap_resamples_used")])
        e = res["H2"]
        rows.append([DS[d], "H2 SelfClean@1k − hash@1k, 10%", ci(e, 4), ci(e, 4, ("hier_lo", "hier_hi")) if "hier_lo" in e else "n/a",
                     p(e["p_one_sided"]), e.get("delta_class", "–"), e.get("bootstrap_resamples_used")])
        e = res["H3"]["slope"]
        rows.append([DS[d], "H3 slope b (stratum effects)", ci(e, 4), ci(e, 4, ("hier_lo", "hier_hi")) if "hier_lo" in e else "n/a",
                     p(e["p_one_sided"]), "–", e.get("bootstrap_resamples_used")])
        e = res["H3"]["pooled_slope_sensitivity"]
        rows.append([DS[d], "H3 pooled slope (sensitivity)", ci(e, 4), "n/a", p(e["p_one_sided"]), "–",
                     e.get("bootstrap_resamples_used")])
    o.append("## S3. Confirmatory estimates\n")
    o.append(table(["Dataset", "Test", "Estimate (95% CI)", "Hierarchical bootstrap", "p (one-sided)", "δ class",
                    "Resamples used"], rows))
    o.append(table(["Test", "Raw p", "Holm p", "Supported"],
                   [[k, r(holm["raw"][k], 4), r(holm["holm"][k], 4), "yes" if holm["supported"][k] else "no"]
                    for k in holm["holm"]]))
    for d in DS:
        h = R[d]["H1"]["per_rate"]["0.1"]
        o.append(f"{DS[d]} H1 10% upper bound to 5 decimals: {r(h['hi'], 5)}. H1 IUT p = {r(R[d]['H1']['p_iut'], 5)}. "
                 f"H3 identifiable: {R[d]['H3']['identifiable']}; recall spread by stratum: "
                 + ", ".join(f"{k} {r(v, 3)}" for k, v in R[d]["H3"]["recall_spread"].items())
                 + f". H3b: difference {r(R[d]['H3b'].get('diff_point'))} ({r(R[d]['H3b'].get('diff_lo'))} to "
                 f"{r(R[d]['H3b'].get('diff_hi'))}), p = {p(R[d]['H3b'].get('p_one_sided'))}.\n")
        c2 = R[d]["H2_calibrated_descriptive"]
        o.append(f"{DS[d]} H2 at calibrated thresholds (descriptive): {ci(c2, 4)}, p = {p(c2['p_one_sided'])}.\n")

    # S4 uncleaned and calibrated cells
    for d in DS:
        C = R[d]["cells"]
        ex = R[d]["exposed"]
        rows = []
        for t in ("1", "2", "3", "4"):
            for rt in RATES:
                k = f"t{t}|r{rt}|none"
                if k not in C:
                    continue
                e = C[k]["vs_reference"]
                xs = [float(x["exposure_fraction"]) for x in runs if x["dataset"] == d and x["leak_type"] == t
                      and x["rate"] == rt and x["detector"] == "none" and "calibrated" in x["note"] and x["exposure_fraction"]]
                xf = st.mean(xs) if xs else None
                rows.append([t, rt, r(C[k]["realised_rate"], 4), r(xf, 3) if xf is not None else "n/a", len(C[k]["seeds"]),
                             ci(e, 4), ci(e, 4, ("hier_lo", "hier_hi")), e["delta_class"]])
        o.append(f"## S4{d[0]}. {DS[d]}: uncleaned inflation by type and rate\n")
        o.append(table(["Type", "Rate", "Realised rate", "Exposure fraction (mean over seeds)", "Seeds", "Inflation (95% CI)", "Hierarchical",
                        "δ class"], rows))
        nb = R[d]["null_branch"]
        o.append("Null branch (upper bound < δ): " + "; ".join(
            f"{k}: {'n/a' if v is None else ('yes' if v['no_material_inflation'] else 'no') + ' (max upper ' + r(v['upper'], 4) + ')'}"
            for k, v in nb.items()) + "\n")
        rows = []
        for t in ("1", "2", "3"):
            for rt in RATES:
                unc = C.get(f"t{t}|r{rt}|none", {}).get("vs_reference", {}).get("estimate")
                for det in DET + [x + "@default" for x in ("cleanvision", "fastdup")]:
                    k = f"t{t}|r{rt}|{det}"
                    if k not in C:
                        continue
                    c = C[k]
                    e = c["vs_reference"]
                    ret = e["estimate"] / unc if unc not in (None, 0) else None
                    rows.append([t, rt, DET_NAME.get(det.split("@")[0], det) + (" (default)" if "@default" in det else ""),
                                 r(c["recall"]), r(c["precision"]), r(c["ap"]), r(c["flagged"], 1), r(c["clean_removed"], 1),
                                 ci(e, 4), e["delta_class"], r(ret, 2) if ret is not None else "n/a"])
        o.append(f"## S5{d[0]}. {DS[d]}: detectors at calibrated (and default) thresholds\n")
        o.append(table(["Type", "Rate", "Detector", "Recall", "Precision", "AP", "Flagged", "Clean removed",
                        "Residual (95% CI)", "δ class", "Retained fraction"], rows))
        o.append("Retained fraction = residual / uncleaned inflation (prereg §6), for every cell; it is unstable and not "
                 "interpretable where uncleaned inflation is close to zero (all NIH Type 3 cells; HAM10000 at 1% and 5%).\n")
        rows = []
        for rt in ("0.1", "0.25"):
            for m in ("0.5", "1", "2"):
                for det in DET + ["cleanlab", "random"]:
                    k = f"t3|r{rt}|{det}@budget{m}"
                    if k not in C:
                        continue
                    c = C[k]
                    rows.append([rt, m, DET_NAME[det], r(c["recall"]), r(c["ap"]), ci(c["vs_reference"], 4),
                                 c["vs_reference"]["delta_class"]])
        o.append(f"## S6{d[0]}. {DS[d]}: operating-curve arm (Type 3, removal budget × k)\n")
        o.append(table(["Rate", "Budget", "Scorer", "Recall", "AP", "Residual vs reference (95% CI)", "δ class"], rows))

    # S7 secondary estimands
    for d in DS:
        res = R[d]
        rows = []
        for k, e in res["exposed"].items():
            rows.append(["Exposed subset", k, r(e.get("exposure_fraction"), 3), str(e.get("labels_used")), ci(e, 4),
                         e["delta_class"]])
        for k, e in res["size_adjusted"].items():
            rows.append(["Size-adjusted (cleaned − size control)", k, "", "", ci(e, 4), e["delta_class"]])
        for k, e in res["composition_adjusted"].items():
            rows.append(["Composition-adjusted (" + ("uncleaned" if k.endswith("none") else "hash-cleaned") + " − donor)",
                         k, "", "", ci(e, 4), e["delta_class"]])
        o.append(f"## S7{d[0]}. {DS[d]}: exposed subset, size and composition controls\n")
        o.append("Label indices: HAM10000 0 akiec, 1 bcc, 2 bkl, 3 df, 4 mel, 5 nv, 6 vasc (eligible: 0, 1, 2, 4, 5); "
                 "NIH 0–13 in the dataset's finding order, 13 = hernia not eligible (eligible list in results.json).\n")
        o.append(table(["Estimand", "Cell", "Exposure fraction", "Labels used (index into the full label list)", "Estimate (95% CI)",
                        "δ class"], rows))

    # S8 controls (TOST)
    for d in DS:
        rows = []
        for g, v in R[d]["controls"].items():
            for k, e in v.items():
                rows.append([g, k, r(e["estimate"], 4), f"{r(e['lo90'], 4)} to {r(e['hi90'], 4)}", p(e["p_tost"]),
                             "yes" if e["equivalent"] else "no"])
        for k, e in R[d]["H5"]["per_rate"].items():
            rows.append([f"H5 external ({R[d]['H5']['external']})", f"Type 3 {k}", r(e["estimate"], 4),
                         f"{r(e['lo90'], 4)} to {r(e['hi90'], 4)}", p(e["p_tost"]), "yes" if e["equivalent"] else "no"])
        o.append(f"## S8{d[0]}. {DS[d]}: equivalence controls (TOST at ±δ, 90% interval)\n")
        o.append(table(["Control", "Cell", "Difference", "90% interval", "p (TOST)", "Equivalent"], rows))
        rows = []
        C = R[d]["cells"]
        for rt in ("0.1", "0.25"):
            for m in ("0.5", "1", "2"):
                for det in ("cleanlab", "random"):
                    k = f"t3|r{rt}|{det}@budget{m}"
                    if k in C:
                        rows.append([rt, m, DET_NAME[det], ci(C[k]["vs_reference"], 4)])
        o.append(f"Cleanlab and random removal, each against the reference ({DS[d]}):\n")
        o.append(table(["Rate", "Budget", "Arm", "Difference vs reference (95% CI)"], rows))

    # S9 calibration and subgroups
    for d in DS:
        rows = []
        for k, v in R[d]["calibration"].items():
            rows.append([k] + [ci(v[m], 4) if m in v else "n/a" for m in ("ece", "brier")])
        o.append(f"## S9{d[0]}. {DS[d]}: calibration differences (Type 3)\n")
        o.append(table(["Cell", "ECE difference (95% CI)", "Brier difference (95% CI)"], rows))
        rows = []
        for k, v in R[d]["subgroups"].items():
            for sg, e in v.items():
                if isinstance(e, dict) and "estimate" in e:
                    rows.append([k, sg.replace("sub:", ""), ci(e, 4), e.get("delta_class", "")])
        o.append(f"## S10{d[0]}. {DS[d]}: subgroup residuals (Type 3; subgroups in which every eligible label has ≥ 20 positives and ≥ 20 negatives)\n")
        o.append(table(["Cell", "Subgroup", "Estimate (95% CI)", "δ class"], rows))

    # S11 Jaccard
    for d in DS:
        agg = {}
        for j in R[d]["jaccard"]:
            if j["leak_type"] == 3 and j["rate"] in (0.1, 0.25):
                agg.setdefault((j["rate"], j["a"], j["b"]), []).append(j["jaccard"])
        rows = [[rt, DET_NAME[a_], DET_NAME[b_], r(st.mean([x for x in v if x == x]), 3) if any(x == x for x in v) else "n/a (nothing flagged)"]
                for (rt, a_, b_), v in sorted(agg.items())]
        o.append(f"## S11{d[0]}. {DS[d]}: Jaccard overlap of flagged sets (Type 3, calibrated, mean over seeds)\n")
        o.append(table(["Rate", "Detector A", "Detector B", "Jaccard"], rows))

    # S12 descriptive per-run: all-label AUROC and external sensitivity, uncleaned Type 3 minus reference
    rows = []
    for d in DS:
        dr = [x for x in runs if x["dataset"] == d]
        ref = {x["seed"]: x for x in dr if x["rate"] == "0.0" and x["detector"] == "none"}
        for rt in RATES:
            cell = {x["seed"]: x for x in dr if x["leak_type"] == "3" and x["rate"] == rt and x["detector"] == "none"
                    and "calibrated" in x["note"]}
            def md(k):
                v = [float(cell[s][k]) - float(ref[s][k]) for s in cell if s in ref and cell[s][k] and ref[s][k]]
                return r(st.mean(v), 4) if v else "n/a"
            rows.append([DS[d], rt, len(cell), md("T_all"), md("ext_primary"), md("ext_s1"), md("ext_s2") if d == "nih" else "–",
                         md("slope"), md("intercept")])
    o.append("## S12. Descriptive (seed-mean differences, no interval): uncleaned Type 3 minus reference\n")
    o.append(table(["Dataset", "Rate", "Seeds", "Macro AUROC all labels", "External primary", "External sens. 1",
                    "External sens. 2", "Cal. slope", "Cal. intercept"], rows))
    o.append("Calibration slope and intercept differences were not computed by the frozen analysis code; the seed means here are descriptive. "
             "Subgroups appear in S10 only where every eligible label has at least 20 positives and 20 negatives in the subgroup "
             "(HAM10000 'unknown' age and 'vienna_dias' source, and NIH 'unknown' values, did not qualify).\n")
    o.append(manuscript_values(R, runs, root))
    Path(a.out).write_text("\n".join(o))
    print("written", a.out, sum(len(x) for x in o))


if __name__ == "__main__":
    main()
