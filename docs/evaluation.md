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

## Pipeline on a sample clip (CPU laptop, i5-7300U)

Clip `0bfacc_0` (DFL, 1080p 25 fps), first 100 processed frames at stride 2.

| model            | FPS (detect+track+teams) | ball seen (raw / cleaned) | team tracks / referee tracks |
|------------------|--------------------------|---------------------------|------------------------------|
| yolo11n (COCO)   | 0.66                     | 72% / 90%                 | 78 / 0 (no referee class)    |
| players.pt (ours)| 0.47                     | 80% / 98%                 | 31 / 6                       |

Team assignment (colour method) put every on-pitch player in the right team on the
checked frame. Accuracy on a labeled crop sample: TODO (`scripts/eval_teams.py`).
