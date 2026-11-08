# medimg-leakage-detector-benchmark

**Paper 3 of the Clinical AI Publication Programme: how much leakage inflation survives automated cleaning?**

> **Research code. This is not a clinical tool, is not diagnostic, and has not been clinically validated.**
> Any use in a care setting would need local validation on the deploying organisation's own data.

## What this repository is

A controlled validation study of automated data-leakage detectors for medical image datasets.
Existing detectors are mostly scored on ranking metrics (AUROC, AP) for finding duplicate or same-patient pairs.
This study asks a different question: **after a detector has cleaned a leaky train/test split, how much of the inflated
classifier performance is still there?**

Ground truth comes from (a) masked real identifiers (NIH ChestX-ray14 patient ID, HAM10000 lesion ID) and
(b) leakage injected at known rates and types. Headline measure: residual AUROC inflation versus a leakage-free,
patient-level reference split, with patient-level bootstrap 95% CIs, plus calibration and subgroup effects.

Status: **pre-registration v0.1 DRAFT** (not frozen). No experiments have been run. See `docs/prereg/`.

## Layout

| Path | Purpose |
| --- | --- |
| `docs/prereg/` | Pre-registration note (versioned) and deviations log |
| `registers/` | Dataset/licence register, detector register, provenance log, run log schema |
| `configs/` | Run configs (one resolved config per run, hashed) |
| `src/medimg_leakage/` | Leakage injection, detector wrappers, evaluation code (written for this paper only) |
| `scripts/` | Entry-point scripts |
| `runs/` | Run logs (IDs `P3-YYYYMMDD-NNN`), no data |
| `outputs/` | Generated tables and figures (from run logs only) |
| `manuscript/` | Draft (IMRaD, British English) |
| `data/` | Local only, git-ignored. No datasets are committed |

## Rules (see `CLAUDE.md`)

Patient-level splits; preprocessing fitted on training data only; test data touched once per final configuration;
every number traces to a logged run; no results in drafts without a run ID; licences recorded before any dataset is used.

## Data and licences

Public datasets only. Each dataset's source, version, licence and commercial-use status is recorded in
`registers/dataset_register.csv` before use. Several candidate datasets are research or non-commercial only; anything
derived from them inherits those limits.

## Licence

Code: Apache-2.0 (see `LICENSE`). Dataset licences are separate and are not changed by this code licence.

## AI-use disclosure

Drafting and code were written with assistance from Claude (Anthropic). The author is responsible for every claim.
