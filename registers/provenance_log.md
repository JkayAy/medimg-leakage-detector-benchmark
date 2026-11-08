# Provenance log (Paper 3)

Every cleaning step: what it changed, how many images/patients, and why. Entries are appended, never edited.

| Date | Step | Dataset/manifest hash | Items before | Items after | Change and reason | Run ID |
| --- | --- | --- | --- | --- | --- | --- |
| (none yet) | | | | | | |
| 2026-11-08 | HAM10000 obtained (Harvard Dataverse v4.0, downloaded by the author in a browser after accepting the terms) | n/a | n/a | 10,015 images (5,000 + 5,015 across 2 zips); metadata 10,015 rows, columns lesion_id,image_id,dx,dx_type,age,sex,localization,dataset | SHA-256: HAM10000_images_part_1.zip 6202a599129c2efe81c25aea8586d422eeda8a4fae5df49dd7b7bbf956d419db; HAM10000_images_part_2.zip 9677f30118c21ecc667a147de369d89acb25efab046fd32f6b13ad677ce2d6d0; HAM10000_metadata de17ec44cb25ea9c3f6378ba18d69224c740afd62e86ec2edc6a894d6aa663d3. Automated API download was refused (HTTP 403), so the files were downloaded manually | n/a |
| 2026-11-08 | HAM10000 224 px cache built; byte-identical source files checked against lesion IDs | b3df446402f5de449087fa1b305f355da90dc7cc7b08fa3b9a90649ba2ac2685 | 10,015 images | 10,015 images (nothing removed) | 2 pairs of byte-identical source JPEGs: ISIC_0029938 = ISIC_0024777 (both HAM_0001895, nv) and ISIC_0029861 = ISIC_0024366 (both HAM_0002300, nv). Each pair shares a lesion_id, so the lesion-level split always keeps the pair on one side and they cannot leak between train and test. Kept, not removed. They do count towards exact-duplicate detector results and must be excluded from, or reported separately in, the injected ground truth | P3-TIMING-20261108-202027-ham (cache); timing pod l269ota3uc02z2 (listing) |
