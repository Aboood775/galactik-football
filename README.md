# Koora AI (كورة)

Football match analytics from video: tracking, team assignment, tactical 2D view, possession,
player stats and an AI match report (Arabic + English). See `CLAUDE.md` for the full design.

> Work in progress. The full README (demo, architecture, evaluation) comes in Phase 9.

## Quick start

```powershell
uv sync
uv run python scripts/download_sample.py
uv run python cli.py analyze data/videos/0bfacc_0.mp4 --out data/outputs/
uv run pytest
uv run ruff check .
```

## Training (Kaggle / Colab GPU)

- `training/train_detection.ipynb`: YOLO detector for player / goalkeeper / referee / ball.
  Instructions at the top of the notebook. Put the result in `data/weights/players.pt`.

## Datasets & licenses

- [football-players-detection](https://universe.roboflow.com/roboflow-jvuqo/football-players-detection-3zvbc)
  by Roboflow, CC BY 4.0.
- Sample clips: DFL - Bundesliga Data Shootout (Kaggle). Development only, not redistributed.
