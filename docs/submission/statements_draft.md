# Statements for the JMI manuscript (DRAFT, 11 Nov 2026; author to review)

All wording is draft. Items in [brackets] depend on results or on the author's decision.

## Keywords (3–6)
data leakage; deduplication; near-duplicate detection; chest radiography; dermoscopy; evaluation methodology

## Disclosures
The author declares no conflicts of interest. This work received no specific funding; the author paid for all compute personally.

## Code, Data, and Materials Availability
- **Code:** all code needed to reproduce the experiments, including split generation, leakage injection, detector scoring, training, evaluation, run logs, figure generation and the frozen pre-registration, will be released at [public GitHub URL and archived DOI, e.g. Zenodo] under [licence: see LICENSE in the repository]. The repository is private until submission.
- **Data:** all datasets are public and are not redistributed.
  - NIH ChestX-ray14 is available from the NIH Clinical Center (https://nihcc.app.box.com/v/ChestXray-NIHCC).
  - HAM10000 is available from Harvard Dataverse (https://doi.org/10.7910/DVN/DBW86T, CC BY-NC 4.0).
  - CheXpert validation and test images and radiologist labels are available from Stanford AIMI under the Stanford University research use agreement (https://stanfordaimi.azurewebsites.net). They are used under that agreement for evaluation only; no CheXpert images, derived images or split lists are shared. The released code regenerates every split from the original files.
  - PAD-UFES-20 is available from Mendeley Data (https://doi.org/10.17632/zr7vgbcyr2.1, CC BY 4.0).
- **Derived materials:** split files, injected-leakage manifests and per-run predictions for NIH ChestX-ray14, HAM10000 and PAD-UFES-20 will be shared where the source licences allow, which excludes all CheXpert-derived material.
- **Models:** trained models are not released. All start from ImageNet-pretrained weights (non-commercial research terms), and none is intended for clinical use.

## Ethics / human participants
This study is a secondary analysis of publicly available, de-identified image datasets, used under their published terms of use. No new data were collected from human participants. [Author to confirm how to word whether institutional ethics review was required; as an independent researcher there is no institutional board. Check JMI's expectation at submission. UNVERIFIED.]

## Use of artificial intelligence tools (Materials and Methods paragraph)
The author used Claude (Anthropic), a large language model–based assistant, under the author's direction and review for the following:
- literature search support;
- writing and testing analysis and experiment code;
- managing cloud compute runs;
- drafting and editing text.

All design decisions were made by the author and recorded in a pre-registration before the main experiments. All numerical results come from logged runs. The author checked every reference against its source and takes full responsibility for the content. [Adjust to the actual use at submission; SPIE requires research-related AI use to be described in Methods.]

## Contributor roles (CRediT)
Ayodele Kolawole: Conceptualization, Data curation, Formal analysis, Funding acquisition (self-funded), Investigation, Methodology, Project administration, Resources, Software, Validation, Visualization, Writing – original draft, Writing – review & editing.

## Biography (75 words maximum; author to edit)
Ayodele Kolawole is an independent artificial intelligence engineer and researcher in the United Kingdom. He received his MSc degree in artificial intelligence with distinction from Teesside University and his BSc degree in computer science from the University of Ilorin. His research interests include evaluation methodology for medical imaging AI, data leakage and curation, and explainable AI for chest radiography. [68 words]

## Acknowledgments
[Any people to thank.] [Language-editing AI use, if any, disclosed here as well.]
