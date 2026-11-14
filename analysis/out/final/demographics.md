# Table S13. Characteristics of images by partition (share of images in each partition)

Produced on 14 Nov 2026 (CPU pod mhofvswlq50axn) from `/workspace/p3/cache/{ham,nih}_224_index.csv` and the grid's saved split (`/workspace/p3/grid/{ham,nih}/split.csv`, the split used by every run) with pandas `crosstab(normalize='columns')`, rounded to 3 decimals; age bands as in `src/medimg_leakage/experiment.py`. Output transcribed verbatim below. Aggregate counts only; no image- or patient-level data.

## HAM10000 (10,015 images: train 6,004; val 1,006; calib-T 805; calib-P 194; T 1,606; P 400)

| Variable | Level | calib-P | calib-T | P | T | train | val |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sex | female | 0.418 | 0.468 | 0.44 | 0.462 | 0.459 | 0.418 |
| Sex | male | 0.582 | 0.528 | 0.555 | 0.531 | 0.536 | 0.574 |
| Sex | unknown | 0.0 | 0.004 | 0.005 | 0.007 | 0.005 | 0.008 |
| Age band | 18-39 | 0.223 | 0.167 | 0.188 | 0.156 | 0.161 | 0.171 |
| Age band | 40-59 | 0.358 | 0.487 | 0.341 | 0.483 | 0.452 | 0.416 |
| Age band | 60-79 | 0.316 | 0.29 | 0.341 | 0.282 | 0.285 | 0.329 |
| Age band | 80+ | 0.088 | 0.051 | 0.083 | 0.058 | 0.075 | 0.06 |
| Age band | <18 | 0.016 | 0.005 | 0.048 | 0.021 | 0.026 | 0.025 |
| Image source | rosendahl | 0.289 | 0.186 | 0.285 | 0.201 | 0.23 | 0.237 |
| Image source | vidir_modern | 0.67 | 0.27 | 0.652 | 0.263 | 0.332 | 0.337 |
| Image source | vidir_molemax | 0.005 | 0.516 | 0.0 | 0.496 | 0.393 | 0.382 |
| Image source | vienna_dias | 0.036 | 0.029 | 0.062 | 0.04 | 0.046 | 0.045 |
| Age (years) | mean (SD) | 52.7 (18.5) | 52.2 (15.1) | 52.2 (19.7) | 51.6 (16.3) | 51.8 (17.1) | 52.2 (17.1) |

Shares within each variable sum to 1 (within rounding) in every partition.

## NIH ChestX-ray14 (112,120 images: train 68,664; train excluded 4; val 12,079; calib-T 6,348; calib-P 4,062; T 12,768; P 8,195)

| Variable | Level | calib-P | calib-T | P | T | train | val |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sex | F | 0.418 | 0.43 | 0.425 | 0.436 | 0.438 | 0.434 |
| Sex | M | 0.582 | 0.57 | 0.575 | 0.564 | 0.562 | 0.566 |
| Age band | 18-39 | 0.256 | 0.272 | 0.28 | 0.29 | 0.282 | 0.242 |
| Age band | 40-59 | 0.406 | 0.418 | 0.444 | 0.441 | 0.438 | 0.465 |
| Age band | 60-79 | 0.278 | 0.25 | 0.235 | 0.222 | 0.222 | 0.224 |
| Age band | 80+ | 0.004 | 0.005 | 0.009 | 0.009 | 0.009 | 0.013 |
| Age band | <18 | 0.056 | 0.054 | 0.033 | 0.038 | 0.05 | 0.056 |
| View position | AP | 0.45 | 0.325 | 0.44 | 0.338 | 0.404 | 0.434 |
| View position | PA | 0.55 | 0.675 | 0.56 | 0.662 | 0.596 | 0.566 |
| Age (years) | mean (SD) | 47.3 (17.1) | 46.6 (17.0) | 47.4 (16.1) | 46.6 (16.3) | 46.4 (16.6) | 47.3 (16.8) |

Note: the pool P (follow-up images of multi-image groups) differs in composition from T: on HAM10000 it contains almost no vidir_molemax images (0.0 against 0.496 in T) and more vidir_modern images; on NIH it has more AP views (0.44 against 0.34). Type 3 leaked images therefore differ in source or view mix from the test images they leak.
