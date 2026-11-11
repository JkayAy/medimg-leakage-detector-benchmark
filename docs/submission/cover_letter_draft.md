# Cover letter (DRAFT; finalise after results and hostile review)

Dear Editor,

Please consider the enclosed manuscript, "[Title]", for publication as a Research Paper in the Journal of Medical Imaging.

**Problem.** Medical imaging AI is often evaluated on datasets that contain several images per patient or per lesion. When images of the same patient fall on both sides of a train/test split, test performance is inflated. Automated duplicate and data-cleaning tools are increasingly used as a safeguard, but they are usually judged by how well they rank duplicate pairs, not by how much of the inflation they remove.

**What this study does.** We injected leakage of known type and amount into chest radiograph (NIH ChestX-ray14) and dermoscopy (HAM10000) datasets: exact copies, perturbed copies and different images of the same patient or lesion. We then cleaned the training sets with seven automated detectors, ranging from hashing and embedding similarity to self-supervised and patient-linking methods, with a label-error tool as a negative control. For each detector we measured the inflation in classifier AUROC that remains after cleaning, against a patient-level reference split. The design, hypotheses and analysis were pre-registered before the main experiments. External evaluation used CheXpert and PAD-UFES-20.

**Main findings.** [2–3 sentences from logged results, with intervals.]

**Why JMI.** The work is an evaluation-methodology study for medical imaging AI. It informs how evaluators and developers should curate validation sets, which fits JMI's scope in computer-aided diagnosis and technology assessment methodology.

The manuscript has not been published and is not under consideration elsewhere. [A preprint is posted at arXiv/medRxiv: identifier, if applicable.] The author declares no conflicts of interest. Use of AI tools is described in Materials and Methods.

Sincerely,
Ayodele Kolawole
Independent researcher, United Kingdom
ORCID 0009-0007-7758-7689 · info@ayokolawole.co.uk
