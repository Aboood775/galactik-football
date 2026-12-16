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
