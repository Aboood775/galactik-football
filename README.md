# Galactik Football

Football match analytics from a single video: player / referee / ball detection and tracking,
automatic team split, a top-down tactical map, live possession, passes, player physical stats,
space control and best-pass suggestions. An AI match report (Arabic + English), an API and a
mobile app are next. See `DESIGN.md` for the full design.

> Work in progress. The full README with GIFs and architecture lands in Phase 9.

## Demo

![Players with team colours, tracking IDs and speeds, ball trail, possession bar and tactical inset](docs/images/match_overview.jpg)

| Short pass: ball trail in the passing team's colour | Long ball from the goalkeeper, followed across the pitch |
|---|---|
| ![Short pass](docs/images/match_short_pass.jpg) | ![Long pass](docs/images/match_long_pass.jpg) |

Each player: ellipse in team colour, tracking ID (not shirt number) and speed. Red marker = ball
holder. Bottom bar = live possession. Top right = tactical view.

## What it produces

| Tactical view (space control + ball trail of a long pass) | Passing network |
|---|---|
| ![Tactical view](docs/images/tactical_view.png) | ![Passing network](docs/images/passing_network.png) |

| Team heatmap | Offside line on a frame |
|---|---|
| ![Team heatmap](docs/images/heatmap_team.png) | ![Offside line](docs/images/offside_line.png) |

Per match: `annotated.mp4` (team-coloured ellipses, IDs, speed, ball holder, possession bar,
pass trails), `tactical.mp4`, `stats.json`, `possession.json`, `tracks.json`, `heatmaps/`,
`tactics/`.

## Pipeline

| Step | How | Result |
|---|---|---|
| Detection | YOLO11s fine-tuned at 1280 px; sliced inference only when the ball is missed | mAP50 0.91 (players 0.98, ball 0.78) |
| Tracking | ByteTrack, small stable IDs, off-screen time never invented | |
| Teams | SigLIP embeddings → UMAP → KMeans(2), majority vote per track (colour fallback on CPU) | 99–100% on labeled crops |
| Pixels → meters | YOLO11m-pose, 32 pitch landmarks → RANSAC homography, smoothed, last good one reused | pose mAP50-95 0.97 |
| Ball | Constant-velocity Kalman + RTS smoother, Mahalanobis gating, restart after consistent rejections | 91% → 100% coverage |
| Possession | State machine (held / in flight / contested), holder must persist, player height as a local ruler | 94% "who has the ball now" (small labeled sample) |
| Tactics | Passes + network, formation, shape, Voronoi space control, pass-lane scoring, offside line | |

Details, caveats and how each number was measured: [docs/evaluation.md](docs/evaluation.md).

## Quick start

```powershell
uv sync
uv run python scripts/download_sample.py
uv run python cli.py analyze data/videos/0bfacc_0.mp4 --out data/outputs/demo --stride 2
uv run python scripts/make_demo.py data/outputs/demo
uv run pytest
uv run ruff check .
```

Fixed camera (e.g. 5-a-side from a balcony): click the 4 pitch corners once, then analyze:

```powershell
uv run python scripts/calibrate_pitch.py my_match.mp4 --pitch five_a_side
uv run python cli.py analyze my_match.mp4 --pitch five_a_side --calibration configs/calibration/my_match.json
```

Runs CPU-only on a laptop (about 0.5 FPS at stride 2 on a 7th-gen i5); everything tunable is in
`configs/default.yaml`.

## Training (Kaggle / Colab GPU)

- `training/train_detection.ipynb`: player / goalkeeper / referee / ball detector →
  `data/weights/players.pt`.
- `training/train_pitch_keypoints.ipynb`: 32 pitch landmarks → `data/weights/pitch.pt`.

Instructions are at the top of each notebook.

## Datasets & licenses

- [football-players-detection](https://universe.roboflow.com/roboflow-jvuqo/football-players-detection-3zvbc)
  by Roboflow, CC BY 4.0.
- [football-field-detection](https://universe.roboflow.com/roboflow-jvuqo/football-field-detection-f07vi)
  by Roboflow, CC BY 4.0.
- Sample clips: DFL - Bundesliga Data Shootout (Kaggle), used for development; the clips themselves
  are not redistributed. The demo frames above are annotated stills from those clips and will be
  replaced by our own recorded 5-a-side match.
