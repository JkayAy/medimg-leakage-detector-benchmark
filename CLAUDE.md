# Paper 3 repo rules

Repo for Paper 3 only: leakage-detector benchmark (residual inflation after automated cleaning).

- Own code only. Do not import or copy code, checkpoints or results from other papers' repos.
- Own run IDs: `P3-YYYYMMDD-NNN`. Log every run per the evaluation protocol (project doc `01_evaluation_protocol.md`).
- Patient/lesion-level splits. Fit all preprocessing on training data only. Never tune on the test set.
- Never write results into text without a logged run; use `[RESULT: metric, run id]` placeholders.
- Never invent citations, DOIs, dataset statistics or licence terms. Label unverified items `UNVERIFIED`.
- Record dataset licence and commercial-use status in `registers/dataset_register.csv` before using a dataset.
- No GPU runs on the shared pod until Paper 2's pod is stopped and its logs are saved.
- Position outputs as research evidence only. Never call a model diagnostic or clinically validated.
- British English in prose.
- Commits end with the attribution lines required by the session.
