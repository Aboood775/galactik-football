# Evaluation

## Detection (Phase 1)

YOLO11s fine-tuned at 1280 px, 100 epochs requested, on Roboflow
`football-players-detection` v20 (CC BY 4.0). Test split. Kaggle T4, 30 min.

| class      | mAP50 | mAP50-95 |
|------------|-------|----------|
| player     | 0.979 | 0.746    |
| referee    | 0.949 | 0.668    |
| goalkeeper | 0.942 | 0.708    |
| **ball**   | 0.776 | 0.314    |
| **all**    | 0.911 | 0.609    |

## Pitch keypoints (Phase 4)

YOLO11s-pose at 640 px on Roboflow `football-field-detection` v17 (CC BY 4.0), 32 landmarks,
no flips / mosaic. Test split. Kaggle T4, 23 min.

| metric          | value |
|-----------------|-------|
| box mAP50       | 1.000 |
| pose mAP50      | 1.000 |
| pose mAP50-95   | 0.932 |

## Pipeline on a sample clip (CPU laptop, i5-7300U)

Clip `0bfacc_0` (DFL, 1080p 25 fps), first 100 processed frames at stride 2.

| model            | FPS (detect+track+teams) | ball seen (raw / cleaned) | team tracks / referee tracks |
|------------------|--------------------------|---------------------------|------------------------------|
| yolo11n (COCO)   | 0.66                     | 72% / 90%                 | 78 / 0 (no referee class)    |
| players.pt (ours)| 0.47                     | 80% / 98%                 | 31 / 6                       |

Team assignment (colour method) put every on-pitch player in the right team on the
checked frame.

## Team classification (Phase 3)

Crops of detections classed `player` from a clip NOT used during development
(`2e57b9_0`, first 200 frames, one crop per person every 20 frames), exported with
`scripts/eval_teams.py export`. 212 crops: 99 white kit, 96 dark-blue kit, 17 skipped
(10 red goalkeeper crops the detector called `player`, 1 referee, 6 overlapping players).
Labels were assigned by visual inspection by Claude, not by a human: re-check them before
quoting these numbers externally.

| method                         | accuracy (195 crops) | notes                          |
|--------------------------------|----------------------|--------------------------------|
| colour (torso Lab, KMeans 2)   | 100.0%               | instant on CPU                 |
| SigLIP -> UMAP -> KMeans 2     | 99.0%                | ~10x slower on CPU             |

Caveat: white vs dark blue is an easy pair of kits. Similar colours, poor light or a
phone camera (5-a-side) are the cases to test next.
