# Paper 3 compute estimate (8 Nov 2026, planning only)

**Timing source:** the Paper 1 timing test P1-20261102-002 on the same pod type: DenseNet121, 224 px, RTX 4090, bf16, image cache. It ran at about 90 s per epoch on 78.5k images. This number is used only to budget; no Paper 1 result is used.

**Assumptions:**
- NIH run: about 15 min expected with early stopping (about 10 epochs). Worst case is 30 min, at the 20-epoch cap.
- HAM10000 ResNet-50 run: 3–5 min. **This has not been timed.** Time it before committing.
- Rate: USD 0.89/h (RunPod RTX 4090, 2 Nov 2026).

| Design | Conditions per dataset | Seeds | Runs per dataset | GPU hours (both datasets) | Cost (USD) | Days on 1 GPU |
| --- | --- | --- | --- | --- | --- | --- |
| Full grid (7 detectors × 3 types × 5 rates) | 118 | 5 | 590 | 177–344 | 158–306 | 7.4–14.3 |
| Full grid | 118 | 3 | 354 | 106–206 | 95–184 | 4.4–8.6 |
| **Lean grid (recommended)** | 64 | 5 | 320 | 96–187 | 85–166 | 4.0–7.8 |
| Lean grid | 64 | 3 | 192 | 58–112 | 51–100 | 2.4–4.7 |

**Lean grid:**
- **Type 3 (real same-patient / same-lesion leakage):** all 7 detectors at rates 0, 1, 5, 10 and 25%. This covers everything H1–H3 need.
- **Types 1 and 2 (exact and perturbed duplicates):** the hash baseline and SelfClean only, at the four non-zero rates. Every detector catches exact copies, so running all 7 there spends compute without informing the primary estimand.

**Not yet included:**
- **Detector fitting cost.** SelfClean trains its own self-supervised model, so it must be timed. The proposal is to fit each detector once per dataset on the fixed image pool, then score injected images by inference. Redrawing an injection then needs no refitting. This departs from SelfClean's default per-dataset use and must be stated as such.
- **Reused training sets.** Where two detectors remove exactly the same images, the training-set hash is identical, so the run is reused rather than repeated. This can only lower the totals.
- **External evaluation** on CheXpert and PAD-UFES-20 is inference only, so its cost is minor.
- **Storage:** CheXpert v1.0 is a 471 GB download. The current 250 GB volume is too small. Either resize it or download, extract only the frontal validation and test images needed, and delete the zip.

**Schedule.** GPU work starts only after Paper 2's pod has stopped. At 4–8 days of GPU time on one pod, the runs fit before the end of December if they start by about 7 December. Running two pods in parallel halves the wall-clock time at the same cost.

## Chosen design (v0.4, 8 Nov 2026)

There are 55 conditions × 3 seeds = 165 runs per dataset:
- 25% of NIH patients;
- 5 detectors on Type 3, with fastdup on Type 3 only;
- Cleanlab control at one rate.

Assumptions:
- NIH subset run: 4–8 min, scaled from the timing test.
- HAM10000 run: 3–5 min. This is untimed.

Estimate:
- **GPU: about 19–36 hours, or about USD 17–32.**
- Not included: SelfClean fitting (untimed) and extra storage for CheXpert (roughly USD 15–20 a month while the zip is kept; this needs checking).
- **Plan for USD 40–60 all in.**
- The seed escalation rule could add up to 2 seeds to the primary cells only.

## Timing test 1 (8 Nov 2026, not reportable)

Run P3-TIMING-20261108-172415-nih:
- **Hardware:** RTX PRO 4000 Blackwell, 12 vCPU, USD 0.57/h, code commit 4b9e3e6.
- **Data:** NIH 25% patient subset: 28,124 images from 7,701 patients, 19,726 of them training images.
- **Speed:** DenseNet-121 at 224 px, batch 64, bf16, decoding raw 1024 px PNGs from the network volume with 10 workers: **215.5 images/s**, about **91.5 s per training epoch**.
- **Bottleneck:** CPU at 68% and GPU idle at the stop read, so the run is limited by decoding images, not by the GPU.

Implication if we keep decoding raw PNGs:
- An NIH run takes about 15 min at 10 epochs and about 31 min at the 20-epoch cap.
- 165 runs come to about 42–85 GPU hours, or **about USD 24–48 for NIH alone**.
- **Fix:** a one-off Paper 3 image cache, resized to 224 px, then re-time.

Not timed yet:
- **HAM10000:** the Harvard Dataverse API returned HTTP 403.
- **SelfClean:** an environment set-up error (stale virtual environment); fix with `uv venv --clear`.

## Timing test 2 (8 Nov 2026, not reportable; RTX PRO 4000 Blackwell, commit f44ea1d)

**Paper 3 image cache (NIH, 224 px):**
- Covers 112,120 images from 30,805 patients, which matches the NIH readme.
- Built in 265.6 s.
- 0 byte-identical source files.
- Manifest hash db6c6c8b…ae5b.

**Cached training** (run P3-TIMING-20261108-173821-nih):
- DenseNet-121 on the full NIH training split (78,429 images, 70/10/20 patient split): **628.6 images/s**, about **124.8 s per training epoch**.
- That is 2.9× faster per image than decoding raw PNGs.

**SelfClean:** not timed. The run failed because the timing script passed tensors where SelfClean's augmentations expect PIL images. This is fixed in the script.

## Full-grid estimate, v0.5 design (8 Nov 2026)

**Run count:** 118 conditions × 5 seeds = 590 runs per dataset. Runs whose cleaned training set is identical to another condition's are reused, which can only lower this.

**Per-run time:**
- NIH: about 22 min at 10 epochs, about 44 min at the 20-epoch cap (training plus validation).
- HAM10000: about 6 min assumed. **This is untimed** and depends on downloading the data.

**GPU totals:**
- NIH: about 216–433 GPU hours.
- HAM10000: about 59 GPU hours.
- **Total: about 275–490 GPU hours, or USD 160–280 at USD 0.57/h.** SelfClean fitting is not yet included.

**Wall-clock time:**
- On 1 pod: 11–20 days.
- On 3 pods in parallel: 4–7 days.
- Stock of RTX PRO 4000 in EU-RO-1 was LOW on 8 Nov.

**Process note:** pods cannot stop themselves (runpodctl is not configured on the pod), so every run needs a scheduled stop check. In test 2 the pod sat idle for about 23 minutes before it was stopped.

## Timing test 3 (8 Nov 2026, not reportable; RTX PRO 4000 Blackwell, commit 92a8b46)

Pod aczto11wtvsz2h ran from 20:14 to about 20:42 UTC, around USD 0.27. The boot script finished at 20:26; the rest was idle time before the scheduled stop check.

**Checks before use:**
- The code archive's SHA-256 matched (c1a90395…2a2a).
- Both HAM10000 image zips and the metadata file matched the SHA-256 values in `registers/provenance_log.md`.

**HAM10000 image cache (224 px, RGB):**
- 10,015 images from 7,470 lesion IDs, every image listed in the metadata found on disk.
- Built in 25.1 s, after about 5 min to extract the zips (extraction now persists on the volume).
- Manifest hash b3df4464…2685.
- **2 byte-identical source files.** Pre-existing exact duplicates must be checked against lesion IDs and handled under prereg section 7 before any training. Record which pair they are and whether they share a lesion_id in the provenance log.

**Cached training** (run P3-TIMING-20261108-202027-ham):
- ResNet-50 on the HAM10000 training split (6,989 images, 70/10/20 lesion split): **688.6 images/s**, about **10.1 s per training epoch**.

**SelfClean:** not timed again. Two separate faults:
1. The import check in the boot script printed a SyntaxError. This was a shell-quoting bug in the check itself, not an import failure. Fixed.
2. Both SelfClean runs failed in `default_collate` because the dataset returned PIL images. SelfClean 0.0.39 injects its augmentations by assigning `dataset.transform` (`selfclean/utils/utils.py`, `_set_transform`), so the dataset must have a `transform` attribute and apply it. Fixed in `scripts/timing_test.py`; needs a short re-run.

**Revised HAM10000 per-run estimate:** about 2–4 min (10–20 epochs at about 10 s, plus validation and start-up), against the 6 min assumed before. For 590 runs that is about 20–39 GPU hours.

**Revised total for the v0.5 grid:** about 236–472 GPU hours, or **USD 135–270** at USD 0.57/h. SelfClean fitting is still not included.

**Capacity note:** the first two create attempts on 8 Nov (about 19:45 and 19:50 UTC) were refused because no RTX PRO 4000 was free in EU-RO-1; the third succeeded at 20:14. Getting three pods at once for the grid may need retries or a second GPU type, which would have to be timed separately.

## Timing test 4 (8 Nov 2026, not reportable; RTX PRO 4000 Blackwell, commit 109f451)

Pod l269ota3uc02z2 ran from 20:52 to about 21:18 UTC, around USD 0.25. The boot script finished at 21:13.

**SelfClean 0.0.39 now runs.** After the `dataset.transform` fix, both runs exited 0. Each fitted on a random sample of 2,000 images for 1 epoch, and the time includes SelfClean's ranking step.

| Run | Dataset | Images | Epochs | Total seconds |
| --- | --- | --- | --- | --- |
| P3-TIMING-20261108-205431-selfclean | HAM10000 | 2,000 | 1 | 804.2 |
| P3-TIMING-20261108-210948-selfclean | NIH | 2,000 | 1 | 109.3 |

**The HAM10000 figure probably includes one-off set-up.** HAM10000 ran first in a fresh environment, and its images are smaller than NIH's. The likely one-off cost is SelfClean downloading its initial weights and the first CUDA initialisation, but **this is not confirmed**: the per-run log is on the volume at `/workspace/p3/logs/selfclean4_ham.log` and has not been read. Treat 109 s per 2,000 image-epochs as the working figure and 804 s as an upper bound.

**What this means for the grid (planning only):**
- 109 s per 2,000 image-epochs is at most about 0.055 s per image-epoch. This is an upper bound, because the fixed costs (start-up and ranking) are included.
- SelfClean's default training is long. At that rate, 100 epochs on all 112,120 NIH images would take up to about 170 GPU hours, and on all 10,015 HAM10000 images up to about 15 GPU hours. This applies once per dataset under the fit-once design.
- The upper bound is too loose to plan on. **Next:** time 1 epoch against 3 epochs on the same sample to separate the per-epoch cost from the fixed cost. Then fix the SelfClean epoch count and fitting pool in the pre-registration (the SelfClean paper's settings, UNVERIFIED until checked at source) before the freeze.

## Timing test 5 (8 Nov 2026, not reportable; superseded): the results are invalid

Pod btbe3nglx4ic4e ran from 22:04 to about 22:27 UTC, around USD 0.22.

**Results.** The runs reported 123.6 s (NIH, 1 epoch), 110.5 s (NIH, 3 epochs), 102.0 s (HAM10000, 1 epoch) and 99.4 s (HAM10000, 3 epochs). Three epochs were no slower than one, so none of these runs trained.

**Cause, from the SelfClean 0.0.39 source.** The DINO trainer (`core/src/trainers/dino_trainer.py`) looks for `model_best.pth` in the work directory. If it finds one, it loads the checkpoint *and replaces the requested configuration with the saved one, including the epoch count*. Every timing run shared one work directory. So:
- Only the first run, test 4 on HAM10000, actually trained. Its 1 training epoch on 2,000 images took 712 s, per its progress bar.
- Every later run (test 4 on NIH, and all of test 5) loaded that HAM10000 checkpoint and only computed embeddings and rankings, in about 100–125 s.
- The NIH result in test 4 therefore came from a model trained on HAM10000.

**Consequences for the study (pre-registration item before the freeze):**
1. Every SelfClean fit must use a fresh, empty work directory, and the code must refuse to start otherwise. `timing_test.py` now does this, and the experiment code must too.
2. Log each fit's checkpoint path and SHA-256, and confirm in its log that it trained from scratch ("Training from scratch").
3. Add this to the failure-mode list: a stale checkpoint silently changes the detector and its settings, including across datasets.

**The one valid number so far:** about 712 s for 1 DINO epoch on 2,000 HAM10000 images, which is about 0.36 s per image-epoch. This is far slower than classifier training. It may have been held back by first reads from the network volume or by CPU-bound multi-crop augmentation. Timing test 6 re-times it with a fresh work directory for each run.

## Timing test 6 (8 Nov 2026, not reportable; RTX PRO 4000 Blackwell, commit 0097f58)

Pod tealfwz76f0jli ran from 22:29 to 23:53 UTC, around USD 0.80. Every run used a fresh, empty SelfClean work directory. Each run was SelfClean 0.0.39 with default DINO settings (ViT starting from ImageNet DINO weights, 2 global + 12 local crops), batch 64, 10 data-loader workers, on a random sample of 2,000 images resized to 224 px by our dataset class.

| Dataset | Epochs | Total seconds |
| --- | --- | --- |
| NIH | 1 | 792.9 |
| NIH | 3 | 2,078.3 |
| HAM10000 | 1 | 754.9 |
| HAM10000 | 3 | not run (pod terminated early, see below) |

**NIH breakdown:**
- Per epoch: (2,078.3 − 792.9) / 2 = **642.7 s per 2,000 images**, about **3.1 images/s**.
- Fixed cost (start-up, embedding and ranking): 792.9 − 642.7 = **about 150 s** on 2,000 images. The embedding and ranking part grows with N.

HAM10000 at 1 epoch (754.9 s) is within 5% of NIH, even though the source images differ in format and size. Both are resized to 224 px before SelfClean's augmentations, so decoding the source files is not the bottleneck. The HAM10000 3-epoch run was stopped because it would not have changed this conclusion.

**Projection at the current throughput (10 epochs, the `run_on_dataset` default; planning only):**
- NIH, all 112,120 images: about 100 GPU hours, about USD 57.
- HAM10000, all 10,015 images: about 9 GPU hours, about USD 5.
- Both apply once per dataset under the fit-once design.

**This throughput is suspect.** 3 images/s is about 43 crops/s through a small ViT, which is orders of magnitude below what this GPU should manage. The likely bottleneck is the CPU: 14 PIL crops per image across 10 workers, possibly with too many torch threads in each worker. **Next step, before accepting the cost:** one profiling run that logs GPU and CPU use, tries `torch.set_num_threads(1)` in workers and different worker counts, and tries feeding the 224 px cache. Then choose the SelfClean epoch count and fitting pool and write them into the pre-registration.

## Timing test 7: SelfClean profiling (9 Nov 2026, not reportable; RTX PRO 4500 Blackwell, 28 vCPU)

Pod lbcww6jov3f0tz ran from 18:41 to about 19:10 UTC, around USD 0.35. Code commit b45e3f4, boot script 7621034. The run moved to the RTX PRO 4500 with the author's agreement after four RTX PRO 4000 attempts failed for lack of capacity (12:58–13:48 UTC). Each variant was NIH, 600 images, 1 epoch, fresh work directory. GPU use was sampled every 2 s with nvidia-smi and CPU use with vmstat.

| Variant | Workers | Threads per worker | Input | GPU use (mean) | CPU idle (host) | Total seconds |
| --- | --- | --- | --- | --- | --- | --- |
| A baseline | 10 | default | source PNGs | 1% | 86% | 221.7 |
| B | 10 | 1 | source PNGs | 0% | 87% | 236.9 |
| C | 10 | 1 | 224 px cache | 1% | 87% | 207.8 |
| D | 24 | 1 | 224 px cache | 2% | 87% | 184.7 |

**Result: the bottleneck is neither the GPU nor CPU compute.** The GPU is almost idle, and the CPU is mostly idle, even allowing for the fact that vmstat measures over the host's 112 cores rather than the pod's 28. Limiting threads (A→B) changed nothing. Reading from the cache (B→C) and adding workers (C→D) helped by only about 10–20%. The training epoch alone took about 170–190 s for 600 images, roughly 3.5 images/s, the same rate as before.

The thread-oversubscription hypothesis is ruled out. Something in SelfClean 0.0.39's training loop is waiting or running serially. Candidates, none confirmed:
- per-step synchronisation (`.cpu()` copies for the student/teacher accuracy each step);
- the data loader's worker start-up or `pin_memory` with a `DistributedSampler`;
- a slow path in the pretrained `imagenet_dino` backbone.

Next step: one short run with py-spy stack sampling of the main process and one worker during the epoch, to find where the time goes before choosing a fix. Until then the planning figure stays at about 0.3 s per image-epoch, which gives up to about 100 GPU hours for 10 epochs on all of NIH.

## Timing test 8: cause of SelfClean's slowness found (10 Nov 2026, not reportable; RTX PRO 4500)

Pod 3af8nbymf94efg ran from 04:03 to about 04:15 UTC, around USD 0.15. Code b45e3f4, boot script 92f2af9. The py-spy stack dumps failed (permission denied: the container has no ptrace), but cProfile of the main process was enough.

**Cause.** SelfClean 0.0.39's base trainer calls `torch.autograd.set_detect_anomaly(True)` unconditionally (`core/src/trainers/base_trainer.py`, line 95; the source comment says it is there to print tracebacks for failing backward operations). Anomaly mode records a Python stack trace for every forward operation. Each trace calls `linecache.checkcache`, which `stat()`s every source file on the stack, and the SelfClean environment sits on the network volume.

**cProfile of a 335 s run** (600 NIH images, 1 epoch; 233 s inside SelfClean):

| Function | Calls | Time |
| --- | --- | --- |
| `posix.stat` | 156,602 | 223.9 s |
| `torch.fx.traceback.format_stack` → `traceback.extract_stack` | 14,888 | 205.3 s cumulative |
| Backward pass (`run_backward`) | 10 | 2.7 s |

Most of the rest was about 100 s of Python imports from the network volume and 36 s of `import torch`.

So the actual training computation took seconds; about 95% of epoch time went to anomaly-mode bookkeeping. This explains why GPU and CPU both looked idle in test 7: the process was waiting on filesystem metadata calls.

**Fix (to verify in timing test 9):**
1. Turn anomaly mode off by making `torch.autograd.set_detect_anomaly` a no-op before SelfClean builds its trainer. Anomaly mode is a debugging aid and does not change the forward or backward computation. It will be logged per run (`selfclean_anomaly_mode`) and recorded as a deviation from running SelfClean unmodified.
2. Copy the SelfClean environment from the network volume to the pod's local disk at boot, which removes most of the about 100 s of import time per run.

**Also noted, for the methods and failure-mode list:** SelfClean sets `torch.backends.cudnn.benchmark = True`, which makes its fits non-deterministic at the bit level. It must be stated, and seed-to-seed variation of SelfClean's rankings should be reported.

## Timing test 9: SelfClean fix verified (10 Nov 2026, not reportable; RTX PRO 4000 Blackwell, commit 171e4d5)

Pod jp9xi3afnrnpsz ran from 04:21 to about 04:47 UTC, around USD 0.25. Anomaly mode was off. Each run used the 224 px cache, 24 workers, 1 thread per worker, a fresh work directory and a random sample of 2,000 images.

| Dataset | Epochs | Training-loop time | Total seconds (incl. start-up, embedding, ranking) |
| --- | --- | --- | --- |
| NIH | 1 | 27.3 s | 44.2 |
| NIH | 3 | 67.7 s | 80.7 |
| HAM10000 | 1 | 28.1 s | 41.3 |

**NIH breakdown:**
- Per epoch: (80.7 − 44.2) / 2 = **18.3 s per 2,000 images**, about 110 images/s, against 3 images/s before the fix.
- Fixed cost: about 26 s.

| Before the fix (test 6) | After the fix (test 9) |
| --- | --- |
| 643 s per epoch | 18 s per epoch |

That is about 35× faster.

**Projection at SelfClean's default of 10 epochs, fitting once per dataset (planning only):**

| Dataset | Images | Training time | Training cost |
| --- | --- | --- | --- |
| NIH | 112,120 | about 2.8 GPU hours | about USD 1.60 |
| HAM10000 | 10,015 | about 15 GPU minutes | about USD 0.15 |

SelfClean is no longer a material part of the compute budget.

**New risk: SelfClean's own ranking step.** As far as the source shows, SelfClean builds a full pairwise distance matrix over the fitted set for its ranking. That is N² values, about 12.6 billion for all of NIH (tens of GB), so it is likely infeasible there. **Proposed:** use the fitted SelfClean backbone as an embedder in our own `EmbeddingDetector`, which scores each training image by its maximum similarity to T in chunks, and skip SelfClean's full-matrix ranking. This uses SelfClean's learned representation, which is the part being benchmarked, with the same scoring rule as the other embedding detectors. It must be stated as a deviation from SelfClean's end-to-end tool. To check before the freeze: SelfClean's memory use at N = 20,000 or more, and how its paper scores near-duplicates (UNVERIFIED).

**Operational fix:** copying the 5.9 GB SelfClean environment off the network volume took 897 s. Grid pods will install it onto local disk with uv instead, which takes minutes.

## Dry run 10 (10 Nov 2026, NOT REPORTABLE; RTX PRO 4500 Blackwell, commit 9a6e39f)

Pod kldi06b3u2bphm (EU-RO-1, USD 0.72/h) ran from 17:02 to 21:15 UTC, about 4.2 h or **USD 3.04**. Code was cloned on the pod at the exact commit with the read-only token (RunPod secret); HEAD and a clean tree were verified. All runs were logged with `--stage dryrun` and are marked NOT REPORTABLE. Purpose: check the whole pipeline on the real split and time every step. One seed (0), leakage type 3 at 10% only.

**Disclosure for the pre-registration.** This dry run evaluated classifiers on the real test split T. Its numbers must not be used to change any hypothesis, the margin delta, the rates, the threshold rule or the detector set. Only engineering changes (speed, logging) follow from it. The pre-registration will state that this dry run took place and list what it changed.

### Step timings

| Step | HAM10000 | NIH |
|---|---|---|
| Environments (main, SelfClean, fastdup; local disk, uv) | 2.5 min, once | – |
| Item list | 1 s (12,105 keys) | 4 s (128,715 keys) |
| SelfClean fit (10 epochs) + embed | 473 s (fit 450 s, 10,015 images) | 4,753 s (fit 4,683 s, 112,120 images) |
| fastdup | 539 s (PNG write 326 s) | 3,378 s (PNG write 818 s; rest CPU feature extraction, GPU idle) |
| ImageNet ResNet-50 embed | 42 s | 172 s |
| Siamese linker train + embed | 85 s (1,173 train lesions with ≥2 images) | 352 s (8,041 train patients with ≥2 images) |
| One classifier run (train + evaluate) | 49–73 s | 665–997 s |

SelfClean on NIH took 78 min against the 2.8 h estimate from test 9 (that test used 2,000 images; why throughput was higher at full scale is not established). The NIH hash-baseline run took 997 s against 670–760 s for the others: the extra is live pHash scoring against T; scores are cached for later conditions.

### Results (one seed; not reportable)

Macro AUROC with group-bootstrap 95% CI (2,000 resamples).

| Condition | HAM10000 | Flagged / true leaks / clean removed | NIH | Flagged / true / clean |
|---|---|---|---|---|
| Reference (no leakage) | 0.959 [0.950, 0.967] | – | 0.839 [0.831, 0.845] | – |
| Type 3, 10%, uncleaned | 0.968 [0.960, 0.975] | 161 injected | 0.841 [0.834, 0.848] | 1,277 injected |
| Hash baseline | 0.963 | 61 / 7 / 54 | 0.843 | 5 / 1 / 4 |
| pHash + ImageNet embedding | 0.968 (reused uncleaned run) | 0 / 0 / 0 | not run | |
| SelfClean (embeddings, max-cosine) | 0.962 | 1 / 1 / 0 | 0.844 | 72 / 8 / 64 |
| fastdup (embeddings, max-cosine) | 0.969 | 35 / 12 / 23 | not run | |
| CleanVision | exit 0; result line hidden by tqdm (on volume) | | not run | |
| Siamese linker | 0.968 | 4 / 3 / 1 | not run | |
| Cleanlab control (budget = hash baseline) | 0.962 | 61 / 1 / 60 | stopped (old code) | |

Run IDs P3-20261110-001 to -013 (HAM -001 to -009, NIH -010 to -013).

### What the dry run showed (engineering and design, not results)

1. **The pipeline runs end to end** on both datasets: split, injection, all detector embeddings, calibration, cleaning, training, bootstrap evaluation, logging and run reuse (the pHash + ImageNet condition removed nothing, so its identical training set reused the uncleaned run in 15 s).
2. **Type 3 detection is weak at the calibrated thresholds**: no detector removed more than 12 of 161 (HAM10000) or 8 of 1,277 (NIH) injected same-patient images. This is the case Paper 3 studies; nothing more is concluded from one seed.
3. **The calibration-mix threshold does not carry its precision to type-3-only conditions.** Thresholds are set on a calibration mix of types 1–3 at 10% for precision ≥ 0.9. On HAM10000 type 3 the hash baseline's precision was 7/61 = 0.11, and SelfClean's on NIH 8/72 = 0.11. Precision depends on the leak type mix and prevalence. Proposed pre-registration wording (author to decide): keep one threshold per detector (a user does not know the leak type), report achieved precision and clean images removed for every condition, and add a sensitivity analysis at each tool's default threshold.
4. **NIH hash baseline flagged 4 clean images at score 1.0** (pHash distance 0 or identical bytes to a T image from another patient). To check before the freeze: list these pairs and record them in the provenance log, as for the HAM10000 duplicate pairs.
5. **Seed noise versus delta.** Differences between conditions here are of the order of 0.002–0.009 AUROC, and the cleaned NIH runs scored slightly above the uncleaned one, which is seed-level noise. The grid's 5 seeds and paired bootstrap are needed; the pre-registration power check (item still open) should be done by simulation, not from these numbers.
6. **Cleanlab control was too slow**: 1,102 s on HAM10000 with a 2,048-d logistic regression; NIH (14 labels × 5 folds × ~70k rows) would take hours. Fixed in eaa734c: reuse the precomputed ImageNet features; per fold, a scaler and PCA (256 components) fitted on the training part only. One NIH-sized fold fit now takes about 9 s on CPU. The NIH Cleanlab step was not run (the pod had the old code) and was stopped.
7. **Log extraction**: tqdm carriage returns hid CleanVision's result line; fixed in 11a9d76.

### Revised full-grid estimate (v0.5 design, 590 runs per dataset)

- NIH: 11–17 min per run → about 110–170 GPU h, plus one SelfClean fit (1.3 h) and fastdup (0.9 h, CPU-bound).
- HAM10000: about 1–1.2 min per run → about 10–12 GPU h.
- **Total about 125–185 GPU h, about USD 90–135 at USD 0.72/h** (RTX PRO 4500), against 275–490 GPU h in the earlier estimate. Run reuse can only lower this.
- On 3 pods: about 2–3 days wall clock, if capacity is available.

### Seed decision (11 Nov 2026)

10 seeds for the 13 primary H1/H2 conditions per dataset adds 65 runs per dataset, giving 655 runs per dataset. Estimated extra: about 13–20 GPU h, or USD 10–15. The revised total is about 140–205 GPU h, or about USD 100–150 at USD 0.72/h.

## Grid smoke test (11 Nov 2026, NOT REPORTABLE; RTX 4090 secure, USD 0.89/h, commit 1b6288a)

Pod szzi9r6ja2tjmz in EU-RO-1. It was the only GPU obtainable after five capacity failures for RTX PRO 4500, RTX PRO 4000 and RTX 5090 between 10:27 and 12:06 UTC. Runtime 12:07–12:26 UTC (19 min, about USD 0.28). A CPU pod (cpu3c, 2 vCPU, USD 0.06/h, about 1 min) read the logs back from the volume. Stage `gridtest`, output under /workspace/p3/gridtest. External evaluation was skipped because the external caches do not exist yet.

**What was tested:** the full grid pod path for HAM10000:
- bootstrap clone at the exact commit;
- three environments;
- items, SelfClean, fastdup, ImageNet and linker embeddings;
- calibration of six detectors;
- task plan (805 tasks: 655 main + 150 sensitivity);
- the shared-queue worker for 8 tasks;
- self-stop.

| Step | Time (RTX 4090, 16 vCPU) | Dry run 10 (RTX PRO 4500) |
|---|---|---|
| Environments | 1.7 min | 2.5 min |
| SelfClean fit + embed | 328 s | 473 s |
| fastdup | 245 s | 539 s |
| ImageNet embed | 13 s | 42 s |
| Linker | 22 s | 85 s |
| Calibration of 6 detectors | 2 min (CleanVision 116 s; others 1–3 s) | n/a (computed inside runs) |
| One HAM10000 classifier run | 34–56 s | 49–73 s |

**Checks:**
- All 8 tasks finished and none failed. The run IDs were P3-20261111-001 to -008.
- The SelfClean Type 3, 1% task reused the uncleaned run (1.6 s), because SelfClean removed nothing.
- `runpodctl stop` from inside the pod worked: the pod stopped itself at 12:25:56, so a finished pod stops billing GPU time even if nobody checks.

**Calibrated thresholds versus dry run 10:**

| Detector | Smoke test | Dry run 10 |
|---|---|---|
| hash baseline | 0.9375 | 0.9375 |
| pHash + embedding | 1.0 | 1.0 |
| CleanVision | 0.9 | 0.9 (consistent with 9 Nov) |
| fastdup | 0.96328 | 0.96328 |
| SelfClean | 0.997368 | 0.997369 |
| **siamese linker** | **0.9447** | **0.9548** |

The linker retrained on a different GPU and gave a different embedding, so its threshold moved. The SelfClean and linker fits are not bit-reproducible across hardware (cuDNN). The grid fits each once per dataset and saves the embedding with a hash, so every condition uses the same fit; the methods must state this.

**Grid timing implications:**
- HAM10000 per run is about 45 s on a 4090. On three pods the HAM10000 grid (805 tasks, many reused) takes a few hours.
- NIH per-run time on a 4090 is not yet measured. Dry run 10 measured 11–17 min on an RTX PRO 4500.


## Grid v0.7 (11 Nov 2026, replaces the v0.6 task count)

730 tasks per dataset (1,460 in total) instead of 805 (1,610). Reuse is expected wherever a cleaned set equals another run's: rate-0 cells, size controls when a detector flags nothing, and calibrated cells where a detector leaves the leaky set unchanged. New training is mainly the operating-curve arm (240 tasks per dataset, HAM10000 runs about 35–55 s each on an RTX 4090, NIH several minutes each). Estimate: about 115–175 GPU h in total, USD 100–155 at USD 0.89/h, close to the v0.6 figure. Measured times replace this once tier 0 has run. Analysis (`analysis/analyze.py`) runs on a CPU pod: about 15–30 min per dataset with 16 processes (estimate).

## Grid v0.8 smoke test (11 Nov 2026, NOT REPORTABLE; commit 0600122)

Pod hgq3svub54cqp9, NVIDIA L4 secure, EU-RO-1, USD 0.59/h (RTX 4090, RTX PRO 4500, A40, RTX A6000 and RTX A5000 had no capacity). 16:13–17:23 UTC, about 70 min, about USD 0.70; self-stopped, then terminated. Logs read back with a CPU pod (cpu3c, about 1 min). Stage `gridtest`, `P3_SMOKE=1`: tiny random-weight classifier, one seed-0 task per type × cleaning mode × scorer (27 tasks), HAM10000 only, output under /workspace/p3/gridtest7 (unused) and /workspace/p3/gridtest8. Only run status and detector-side records were read; no AUROC on T was looked at.

- **Set-up (L4, 6 vCPU):** SelfClean fit 1,114 s; fastdup 620 s; ImageNet features 48 s; linker 133 s with validation-pair epoch selection; calibration of six detectors 3 min. The thresholds equal the earlier values exactly (hash 0.9375, pHash+embedding 1.0, SelfClean 0.99737, fastdup 0.96328, CleanVision 0.9), so the v0.7 change to calibration negatives did not alter them. Linker 0.94255 (0.9447 and 0.9548 in earlier runs on other GPUs: GPU non-determinism, as stated in the limitations).
- **All 27 tasks succeeded, none failed.** Run time 47–80 s per task. Exceptions: Cleanlab@budget 320 s; CleanVision@budget 251 s (it scores every training row live once; the scores are cached for later seeds).
- **Checks passed:**
  - Type 3 at 25% injects 400 rows (realised rate 0.2491).
  - Every leaky set has the reference size (6,004 rows).
  - The donor control replaces 400 rows.
  - random_removal@hash removes the 68 rows the hash baseline flagged; random_removal@selfclean removes 2.
  - Budget 0.5 × k removes exactly 200 rows, with ties at the cut logged (CleanVision: 6,003 rows tied at score 0, so its budget removal is essentially random beyond its few flags; hash: 348 tied).
  - Reuse works (pHash+embedding and CleanVision@default reused P3-20261111-022).
  - External evaluation is present in every run.
  - The eligible labels are akiec, bcc, bkl, mel and nv, as stated in the pre-registration.
- **Detector-side recall** on Type 3, 25%, budget 0.5 × k ranged from 0.03 (random) to 0.175 (linker). That is a spread of 0.145, above the H3 identifiability bar of 0.10, at one seed and one stratum.

## Actual grid cost (recorded 14 Nov 2026)

Grid (v0.8, 760 tasks per dataset) ran 11–13 Nov 2026 on three NVIDIA RTX PRO 4500 Blackwell pods (USD 0.72/h each, EU-RO-1). Logged run time from the run log: HAM10000 10.7 h, NIH ChestX-ray14 110.8 h (121.5 h; reused runs take seconds). Measured per-run times: HAM10000 about 50–80 s, NIH about 640 s, NIH Cleanlab and CleanVision budget runs about 1,300–1,600 s. RunPod billing for 12–13 Nov: pods about USD 95 (GPU) plus about USD 2.5 CPU and disk, and storage about USD 0.82 per day. USD 27.2 of public-endpoint charges on 12 Nov were not from this project. Final analysis on a 16-vCPU CPU pod (USD 0.48/h) took 24 min; the pod was left running longer than needed (about 5 h, about USD 2.4) because its script restarted after its idle sleep.
