# Galactik Football

Football match analytics from a single video: player / referee / ball detection and tracking,
automatic team split, a top-down tactical map, live possession, passes, player physical stats,
space control and best-pass suggestions, an AI match report (Arabic + English) grounded only on
the computed stats, a FastAPI server and a Flutter app (Android + web) to upload a match and read
the analysis. See `DESIGN.md` for the full design.

**Try the web app:** https://aboood775.github.io/galactik-football/
(the analysis server runs on my laptop, so matches load only while it is online)

> Next: demo media from our own recorded 5-a-side match, 5-a-side pitch calibration from the app,
> and a fixed address for the analysis server.

## Demo

https://github.com/user-attachments/assets/312ce0c6-d4bd-43bc-8b4c-e4629be01339

Each player: ellipse in team colour, tracking ID (not shirt number) and speed. Red marker = ball
holder; light column = best pass option. Bottom = live possession and completed passes.
Top right = tactical view with space control.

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

## How it works

```mermaid
flowchart LR
    V[Match video] --> D[YOLO11 detection<br/>players · keepers · referees · ball]
    D --> T[ByteTrack + stitching<br/>stable IDs]
    T --> TM[Teams<br/>SigLIP / colour → KMeans]
    D --> B[Ball<br/>Kalman + RTS]
    V --> K[Pitch keypoints<br/>YOLO11-pose → homography]
    TM --> M[Positions in meters]
    K --> M
    B --> P[Possession<br/>state machine]
    M --> P
    M --> S[Speed · distance · sprints · heatmaps]
    P --> X[Passes · network · tactics · space control]
    S --> J[(stats.json)]
    X --> J
    J --> R[AI report ar/en<br/>numbers checked]
    J --> O[annotated.mp4 · tactical.mp4]
    J --> API[FastAPI]
    R --> API
    O --> API
    API <--> APP[Flutter app<br/>Android · web]
```

The laptop runs the analysis and the API (`serve --lan`); the phone finds it on the same Wi-Fi.

## Pipeline

| Step | How | Result |
|---|---|---|
| Detection | YOLO11s fine-tuned at 1280 px; sliced inference only when the ball is missed | mAP50 0.91 (players 0.98, ball 0.78) |
| Tracking | ByteTrack + stitching of broken tracks (same team, ≤ 1 s, ≤ 1 player height), small stable IDs, off-screen time never invented | |
| Teams | SigLIP embeddings → UMAP → KMeans(2), majority vote per track (colour fallback on CPU) | 99–100% on labeled crops |
| Pixels → meters | YOLO11m-pose, 32 pitch landmarks → RANSAC homography, smoothed, last good one reused | pose mAP50-95 0.97 |
| Ball | Constant-velocity Kalman + RTS smoother, Mahalanobis gating, restart after consistent rejections | 91% → 100% coverage |
| Possession | State machine (held / in flight / contested), holder must persist, player height as a local ruler | 94% "who has the ball now" (small labeled sample) |
| Physical stats | Hampel outlier filter, 0.8 s smoothing, speed capped at 40 km/h, sprints > 24 km/h for ≥ 1 s | |
| Tactics | Passes + network, formation, shape, Voronoi space control, pass-lane scoring, offside line | |
| AI report | Facts picked from `stats.json` → free LLM (Gemini / Groq / OpenRouter / Ollama) or offline template; every number checked against the facts, goals / cards / score refused, retry then fall back | |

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

## The app

Flutter, Android and web, Arabic (RTL) and English, dark and light.

| Home | Home (light) | Match: tactical map + summary |
|---|---|---|
| ![Home](docs/images/app/home.jpg) | ![Home light](docs/images/app/home_light.jpg) | ![Results](docs/images/app/results_map.jpg) |

| Player card | AI match report | Upload a match |
|---|---|---|
| ![Player card](docs/images/app/player.jpg) | ![Report](docs/images/app/report.jpg) | ![Upload](docs/images/app/upload.jpg) |

**Formation and team shape**: each team's formation from the players' average positions
(natural breaks between the lines, attacking upward), plus team width and depth in meters.

<img src="docs/images/app/formation.jpg" alt="Formation card" width="420">

## API and app

```powershell
uv run python cli.py serve            # http://127.0.0.1:8000/docs
uv run python cli.py serve --lan      # phones on the same Wi-Fi find the laptop by themselves
bash scripts/web_tunnel.sh              # public https tunnel + points the hosted web app at it
uv run python cli.py report data/outputs/demo --provider gemini   # optional, free key in .env
```

- `POST /api/jobs` uploads a video (pitch type, team names), `GET /api/jobs/{id}` shows progress,
  then `/stats`, `/report/{ar|en}` and `/files/...` serve the results (videos re-encoded to H.264).
- `mobile/`: Flutter app for Android and web, Arabic (RTL) and English, dark and light. Home,
  matches, upload, live progress, results (video / map, summary, players), player card
  (heatmap, speed curve), report and stats. On the same Wi-Fi the app finds the laptop by a
  UDP broadcast (`serve --lan`; the network must be Private in Windows and ports 8000/TCP,
  47800/UDP allowed). Over USB: `adb reverse tcp:8000 tcp:8000`.

```powershell
cd mobile
flutter run                 # phone or browser
flutter build apk --release
```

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
  are not redistributed as raw files; the demo video and GIF above are short annotated excerpts.
