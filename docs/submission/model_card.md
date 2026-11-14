# Model card: Paper 3 instrument classifiers (research use only)

**What these models are.** Classifiers trained only as measuring instruments for leakage inflation: DenseNet-121 (NIH ChestX-ray14, 14 findings, multilabel) and ResNet-50 (HAM10000, 7 classes), fine-tuned from ImageNet weights with one fixed, untuned recipe (Methods 2.5). About 1,520 models were trained across conditions and seeds. None is released.

**Intended use.** Research evidence about evaluation methodology only. Not intended for diagnosis, triage, screening or any clinical decision. Not clinically validated. Any clinical use would need local validation on the deploying trust's own data and regulatory assessment; none has been done.

**Data.** NIH ChestX-ray14 (patient-level split; T 12,768 images, 6,162 patients); HAM10000 (lesion-level split; T 1,606 images, 1,494 lesions). External: CheXpert radiologist-labelled validation and test (720 images), PAD-UFES-20 (2,298 smartphone images; different modality).

**Performance (reference models, 10 seeds, mean and range; Table S1).** NIH macro AUROC on T 0.833 (0.831–0.835) over 13 eligible findings; CheXpert 0.808 (0.780–0.823) over five findings. HAM10000 macro AUROC on T 0.952 (0.948–0.955) over five eligible classes; PAD-UFES-20 0.609 (0.588–0.635). Calibration: ECE 0.009 (NIH), 0.026 (HAM10000).

**Performance by subgroup.** Residual-inflation estimates by sex, age band, NIH view position and HAM10000 image source are in Table S10. Absolute subgroup AUROC of the instrument models is not a study outcome.

**Known limits.** One architecture and recipe per modality; labels mined from reports (NIH) are noisy; PAD-UFES-20 is a different modality, so its AUROC is low and not a generalisation estimate; CheXpert pneumonia and pneumothorax have too few positives for reliable AUROC.

**Licences and commercial use.** HAM10000 CC BY-NC 4.0 and CheXpert research use agreement: models trained or evaluated on them cannot be used commercially. ImageNet-pretrained weights carry non-commercial research terms. NIH ChestX-ray14 unrestricted with attribution; PAD-UFES-20 CC BY 4.0. Commercial reuse of any model from this study is therefore not possible; the pipeline code (Apache 2.0) can be reused.
