# Galactik Football — Football Match Analytics — Design

> Project name: **Galactik Football**.

## Goal
One end-to-end system that turns a football video into broadcast-style analytics:
annotated video + 2D tactical map + stats dashboard + AI match report in Arabic + mobile app.

It combines three classic demos into ONE product:
1. **Match analytics**: detect & track players (by team), goalkeepers, referees, ball.
2. **Tactical view**: map every player onto a 2D top-down pitch (homography).
3. **Ball possession**: live possession % per team.

And adds what makes it ours:
4. **Player cards**: distance, top speed, sprints, heatmap, touches per player.
5. **AI match report (Arabic + English)**: an LLM writes a commentator-style analysis from the computed stats only.
6. **Flutter mobile app**: upload a match (e.g. a 5-a-side game filmed on a phone), get the analysis back.

And the advanced tactical layer (phase 2 of the product):
7. **Pass detection + passing network**: who passes to whom, pass counts, network graph per team.
8. **Formation & shape**: detect formation (e.g. 4-3-3) from average positions, team width/depth/compactness, distances between lines.
9. **Space control**: Voronoi / pitch-control map showing which team controls each zone, open spaces between the opponent's lines.
10. **Best pass suggestion**: for the ball holder, rank teammates by openness (distance to nearest defender + passing lane free) and highlight the best option.
11. **Events**: shots, saves and passes from ball-trajectory + holder changes (rule-based first, action-recognition model later).
12. **Offside line (bonus)**: draw the second-last defender line on the 2D pitch for a selected frame and flag offside position.

## Known hard problems (design for them from day 1)
- **Broadcast camera moves and zooms all the time** → per-frame homography from pitch keypoints, smoothed; frames with too few keypoints reuse the last good homography.
- **Players leave the frame** in broadcast view → tracks pause and resume; never invent positions while off-screen; stats only count visible time and say so.
- **Occlusion** (players overlapping) → ByteTrack with tuned buffer + team-consistent ID re-association.
- **Ball is a few pixels** → high-res + sliced inference, interpolation, outlier rejection, Kalman filter for flight.
- **Possession is the hardest part**: it is not only the detector. Use layers: clean ball track → holder candidate per frame (distance in meters) → temporal smoothing (holder must persist N frames) → "ball in flight / contested" states → team possession. Evaluate on hand-labeled clips.
- **Camera angle matters**: a wide, high, fixed camera (tactical cam) gives far better results than the broadcast camera. Support both, recommend tactical cam for our own recordings.

## Outputs per processed match
- `annotated.mp4`: ellipses under players in team colors with stable IDs, triangle on ball, ball-holder marker, speed labels, possession bar.
- `tactical.mp4`: synchronized 2D pitch (radar) view with players and ball.
- `stats.json`: team + player stats.
- `heatmaps/*.png`: per player and per team.
- `report_ar.md`, `report_en.md`: AI match report.

## Tech stack
- Python 3.11+, `uv` for deps.
- **Detection**: Ultralytics YOLO (v8/11) fine-tuned for classes: `player`, `goalkeeper`, `referee`, `ball`.
- **Pitch keypoints**: YOLO pose model fine-tuned to detect pitch keypoints (lines, corners, penalty box points) → homography.
- **Tracking**: ByteTrack via `supervision`.
- **Team assignment**: crop players → embeddings (SigLIP) → UMAP → KMeans(2). Fallback: KMeans on jersey (torso) colors. Goalkeepers assigned to nearest team centroid. Referees excluded.
- **Ball**: separate high-res / sliced inference for the small ball; interpolate missing frames; reject outliers by max jump distance.
- **Camera motion**: needed only if no homography for a frame; otherwise use per-frame homography (smooth it over time).
- **Video I/O & drawing**: OpenCV + `supervision` annotators.
- **Stats**: numpy / pandas. Heatmaps with matplotlib (mplsoccer for pitch drawing).
- **LLM report**: provider-agnostic client (OpenAI-compatible), JSON stats in → report out.
- **API**: FastAPI + background job queue (arq + Redis) for processing uploaded videos.
- **Dashboard**: Streamlit (fast to build) showing videos, stats, player cards, report.
- **Mobile**: Flutter app (later phase) calling the API.
- **Training**: notebooks runnable on Kaggle / Colab free GPU.

## Repo layout
```
galactik_football/
  core/
    config.py
    video.py            # read/write frames, fps handling
    detection.py        # YOLO wrapper, sliced inference for ball
    tracking.py         # ByteTrack wrapper, stable IDs
    teams.py            # team classifier (fit on first N frames, then predict)
    ball.py             # ball filtering + interpolation
    pitch.py            # pitch config (real dimensions in meters, keypoints), homography, view transformer
    possession.py       # ball-holder + possession logic
    metrics.py          # speed, distance, sprints, heatmaps per player/team
    passes.py           # pass detection, passing network
    tactics.py          # formation, team shape, Voronoi space control, best-pass suggestion, offside line
    events.py           # shots, saves (rule-based first)
    annotate.py         # all drawing for annotated + tactical videos
    report.py           # LLM report generation (grounded on stats.json)
    pipeline.py         # orchestrates everything, writes outputs
  api/                  # FastAPI app + jobs
  dashboard/            # Streamlit app
  training/             # notebooks + scripts for detection and pitch keypoint models
  mobile/               # Flutter app (later)
  tests/
  data/                 # gitignored: videos, datasets, weights
cli.py                  # `uv run python cli.py analyze input.mp4 --out outputs/`
```

## Key algorithms (rules)
- **Stable IDs**: ByteTrack + remap IDs to small numbers per team for display.
- **Team classifier**: fit once on crops sampled from the first ~30s, then predict per track and use majority vote over the track's life (no flickering colors).
- **Ball holder**: the player whose feet point (bottom-center of box) is closest to the ball, within a distance threshold (in meters after homography). Keep last holder when ball is in flight.
- **Possession %**: frames held per team / frames with a holder.
- **Speed**: distance in meters between positions over a window of ~5 frames × fps → km/h; cap at 40 km/h to drop glitches; smooth.
- **Distance**: sum of smoothed per-frame displacements in meters.
- **Sprints**: speed > 24 km/h for ≥ 1 s.
- **Heatmap**: 2D histogram of pitch positions, gaussian blur, drawn on a pitch.
- **Pitch size**: configurable (full pitch 105×68 m, 5-a-side pitch e.g. 40×20 m).

## LLM report rules
- Input is ONLY `stats.json` (+ team names). The model must not invent events (no goals, cards or names not in the data).
- Sections: summary, possession & control, standout players (by IDs / names if given), physical stats, tactical notes from positions, key numbers table.
- Arabic version in clear Modern Standard / light Egyptian commentary tone.

## Datasets & licensing
- Detection & pitch keypoints: public football datasets on Roboflow Universe (check each dataset's license).
- Test videos: public research clips (e.g. Kaggle DFL Bundesliga data, SoccerNet with its license terms) and our OWN recorded matches.
- NEVER commit or publish broadcast TV footage (copyrighted). Demo videos for LinkedIn/README use own-recorded matches or properly licensed clips.

## Evaluation (put numbers in README)
- Detection mAP@50 per class on validation set (ball reported separately).
- Tracking: ID switches on a short hand-checked clip.
- Team classification accuracy on a labeled sample of crops.
- Processing speed (FPS) on GPU and CPU.

## Conventions
- Type hints, `ruff` clean, pytest for pure logic (possession, metrics, homography math, ball interpolation).
- Every module usable on its own; pipeline just wires them.
- Config via a single YAML (`configs/default.yaml`), no magic numbers in code.
- Large files (videos, weights, datasets) never in git; download scripts instead.
- Small commits, one feature per commit.
