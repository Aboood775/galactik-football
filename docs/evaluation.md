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

## Possession (Phase 5 vs 5.5)

Clip `0bfacc_0`, full 30 s at stride 2 (375 processed frames). Hand labels every 16 frames
(`scripts/label_possession.py`; labels assigned by Claude from ball-centred crops, not by a
human): 37 frames = 25 white team on the ball, 11 nobody (pass in flight), 1 duel; 10 skipped
(ball not visible).

| metric | Phase 5 simple | Phase 5.5 robust |
|---|---|---|
| team possession (carries last holder) | 100.0% | 100.0% |
| holder-now, pitch distances, 1.5 m | 72.2% | 63.9% |
| holder-now, player-height ruler, 2.0 m (new default) | 94.4% | 94.4% |

Findings:
- With the current pitch model (v1, imprecise) the ball speed from pitch meters was absurd
  (up to 372 m/s), so Phase 5.5 wrongly called many dribbles "in flight". Measuring distance and
  ball speed with the nearby players' height as a ruler fixed it (ball speed median 3.4 m/s,
  p99 8.4 m/s).
- Team possession is trivially 100% here: the white team keeps the ball for the whole clip.
- Robust = simple on this clip: it has almost no flicker or duels, which is what Phase 5.5 adds.
- Caveats: 36 frames from one clip, and the 2.0 m / ruler setting was chosen on these same
  labels (risk of overfitting). Needs a second, labeled clip with both teams on the ball.

### Pitch model v2 (yolo11m-pose, 500 epochs, 1 h 17 min on T4)

Test split pose mAP50-95: 0.932 (v1) -> 0.972 (v2). On 4 frames of `0bfacc_0`
(reprojection error of the fitted homography over the landmarks used, meters):

| frame | v1 points / mean / max | v2 points / mean / max |
|---|---|---|
| 40  | 0 (no homography) | 8 / 0.89 / 1.36 |
| 200 | 13 / 1.72 / 6.37 | 8 / 0.79 / 1.58 |
| 500 | 9 / 1.06 / 2.01  | 8 / 0.88 / 1.44 |
| 700 | 14 / 1.69 / 4.81 | 9 / 0.84 / 1.39 |

Pipeline, first 100 processed frames (stride 2): homography in 53% -> 100% of frames;
median player top speed 35.5 -> 27.0 km/h (max 39.8 -> 34.1); team 0 formation 4-4-1-1
(team 1 still implausible). Landmarks near the camera (bottom of the halfway line) are still
~90 px off; v1 also "invented" off-screen left-goal landmarks that v2 no longer reports.

## Analysis fixes (measured offline on the saved tracks of both clips, no re-run)

| problem | cause | fix | clip `0bfacc_0` | clip `2e57b9_0` |
|---|---|---|---|---|
| speed spikes | speed over 2 processed frames (0.16 s): homography jitter read as sprints | Hampel filter (drop single-frame jumps > 1.5 m), 0.8 s smoothing + speed windows | median top speed 28.9 -> 18.9 km/h; players > 30 km/h 14/36 -> 2/36 | 24.2 -> 16.6 km/h; 9/51 -> 0/51 |
| keeper counted as a player | detector calls the keeper "player" in most frames | track = goalkeeper once >= 25% of its detections (>= 3) say so | - | keeper tracks with 25-40% keeper votes now goalkeepers |
| team colour swaps between clips | KMeans numbers its clusters at random | team 0 = lighter shirts (mean L of the torso crop) | team 0 L 208 vs 130 | team 0 L 216 vs 124 |
| ID switches | ByteTrack breaks one player into several tracks | stitch a new track to one that ended <= 1 s before, <= 1 player height away, same team | 53 -> ~36 tracks | 115 -> ~71 tracks |

Caveat: no hand-labelled identities, so the stitching is checked only for never joining two
teams, not for every join being right.
