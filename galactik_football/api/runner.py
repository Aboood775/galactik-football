"""What the worker does for one job: pipeline -> report -> browser-playable videos."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

from galactik_football.api.jobs import Job, ProgressFn
from galactik_football.core.config import load_config

log = logging.getLogger(__name__)

WEB_VIDEOS = ("annotated", "tactical")


def to_web_video(src: Path, dst: Path) -> bool:
    """Re-encode to H.264 + faststart so browsers and phones can play it (OpenCV writes mp4v)."""
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # ffmpeg missing: the original mp4 is still there
        log.warning("no ffmpeg (%s): %s stays mp4v", e, src.name)
        return False
    cmd = [
        ffmpeg, "-y", "-loglevel", "error", "-i", str(src),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(dst),
    ]  # fmt: skip
    return subprocess.run(cmd, capture_output=True).returncode == 0 and dst.exists()


def list_outputs(out: Path) -> list[str]:
    """Relative paths of the files a client may download."""
    keep = {".mp4", ".json", ".md", ".png"}
    return sorted(
        p.relative_to(out).as_posix()
        for p in out.rglob("*")
        if p.is_file() and p.suffix in keep and p.name != "tracks.json"
    )


def run_job(job: Job, job_dir: Path, progress: ProgressFn) -> dict[str, Any]:
    """Full analysis of an uploaded match. Returns {"summary": ..., "outputs": [...]}."""
    from galactik_football.core import pipeline
    from galactik_football.core.report import generate_report

    opts = job.options
    overrides: dict[str, Any] = {
        "pitch": {"preset": opts.get("pitch", "full")},
        "video": {"frame_stride": int(opts.get("stride", 2)), "max_frames": opts.get("max_frames")},
    }
    if opts.get("calibration"):
        overrides["pitch"]["calibration"] = str(job_dir / "calibration.json")
    cfg = load_config(overrides=overrides)
    out = job_dir / "output"
    src = next(job_dir.glob("input.*"))
    result = pipeline.run(src, out, cfg, progress=progress)

    progress("finalize", 0, 3)
    stats = json.loads((out / "stats.json").read_text(encoding="utf-8"))
    for lang in cfg["report"]["languages"]:
        text, _ = generate_report(stats, lang, cfg["report"])
        (out / f"report_{lang}.md").write_text(text, encoding="utf-8")
    progress("finalize", 1, 3)
    for name in WEB_VIDEOS:
        if (out / f"{name}.mp4").exists():
            to_web_video(out / f"{name}.mp4", out / f"{name}_web.mp4")
    progress("finalize", 3, 3)

    summary = {
        "possession": stats.get("possession"),
        "passes": {t: stats["teams"][t].get("passes") for t in ("team_0", "team_1")},
        "duration_analyzed_s": stats["meta"].get("duration_analyzed_s"),
        "frames": result.frames_processed,
        "processing_s": round(result.seconds, 1),
        "pitch_source": result.extra.get("pitch_source"),
    }
    return {"summary": summary, "outputs": list_outputs(out)}
