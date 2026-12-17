"""Galactik Football HTTP API (FastAPI).

    uv run python cli.py serve            # http://127.0.0.1:8000/docs

POST   /api/jobs                      upload a match video (+ pitch, stride) -> job
GET    /api/jobs                      all jobs, newest first
GET    /api/jobs/{id}                 status, stage, progress 0..1, summary, outputs
DELETE /api/jobs/{id}
GET    /api/jobs/{id}/stats           stats.json
GET    /api/jobs/{id}/report/{lang}   match report (markdown), lang = ar | en
GET    /api/jobs/{id}/files/{path}    an output file (videos, heatmaps, tactics images ...)
GET    /api/health
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse

from galactik_football.api.jobs import DONE, JobStore, Runner, Worker
from galactik_football.core.config import PROJECT_ROOT, load_config

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}
SERVE_EXT = {".mp4", ".json", ".md", ".png", ".jpg"}


def create_app(
    store: JobStore | None = None, runner: Runner | None = None, start_worker: bool = True
) -> FastAPI:
    cfg = load_config()["api"]
    store = store or JobStore(PROJECT_ROOT / cfg["data_dir"])
    if runner is None:
        from galactik_football.api.runner import run_job

        runner = run_job
    worker = Worker(store, runner)
    if start_worker:
        worker.start()

    app = FastAPI(title="Galactik Football API", version="0.1.0")
    app.state.store, app.state.worker = store, worker
    app.add_middleware(
        CORSMiddleware, allow_origins=cfg["cors_origins"], allow_methods=["*"], allow_headers=["*"]
    )

    def job_or_404(job_id: str) -> Any:
        try:
            return store.get(job_id)
        except KeyError:
            raise HTTPException(404, "job not found") from None

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "queued": worker.pending()}

    @app.post("/api/jobs", status_code=201)
    async def create_job(
        video: UploadFile = File(...),
        pitch: str = Form("full"),
        stride: int = Form(2),
        max_frames: int | None = Form(None),
        team_a: str = Form(""),
        team_b: str = Form(""),
    ) -> dict[str, Any]:
        ext = Path(video.filename or "").suffix.lower()
        if ext not in VIDEO_EXT:
            raise HTTPException(400, f"unsupported video type {ext or '?'}")
        if pitch not in load_config()["pitch"]["presets"]:
            raise HTTPException(400, f"unknown pitch preset {pitch}")
        if not 1 <= stride <= 5:
            raise HTTPException(400, "stride must be 1..5")
        job = store.create(video.filename or f"match{ext}", {
            "pitch": pitch, "stride": stride, "max_frames": max_frames,
            "team_names": [team_a.strip()[:40], team_b.strip()[:40]],
        })  # fmt: skip
        limit = cfg["max_upload_mb"] * 1024 * 1024
        size = 0
        with store.input_path(job).open("wb") as f:
            while chunk := await video.read(1 << 20):
                size += len(chunk)
                if size > limit:
                    f.close()
                    store.delete(job.id)
                    raise HTTPException(413, f"video larger than {cfg['max_upload_mb']} MB")
                f.write(chunk)
        worker.submit(job.id)
        return job.to_json()

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return [j.to_json() for j in store.list()]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        return job_or_404(job_id).to_json()

    @app.delete("/api/jobs/{job_id}", status_code=204)
    def delete_job(job_id: str) -> None:
        job_or_404(job_id)
        store.delete(job_id)

    def done_output(job_id: str) -> Path:
        if job_or_404(job_id).status != DONE:
            raise HTTPException(409, "job not finished yet")
        return store.output_dir(job_id)

    @app.get("/api/jobs/{job_id}/stats")
    def get_stats(job_id: str) -> Any:
        return json.loads((done_output(job_id) / "stats.json").read_text(encoding="utf-8"))

    @app.get("/api/jobs/{job_id}/report/{lang}", response_class=PlainTextResponse)
    def get_report(job_id: str, lang: str) -> str:
        if lang not in ("ar", "en"):
            raise HTTPException(404, "lang must be ar or en")
        path = done_output(job_id) / f"report_{lang}.md"
        if not path.exists():
            raise HTTPException(404, "report not available")
        return path.read_text(encoding="utf-8")

    @app.get("/api/jobs/{job_id}/files/{file_path:path}")
    def get_file(job_id: str, file_path: str) -> FileResponse:
        out = done_output(job_id).resolve()
        target = (out / file_path).resolve()
        if out not in target.parents or target.suffix.lower() not in SERVE_EXT:
            raise HTTPException(404, "file not found")
        if not target.is_file():
            raise HTTPException(404, "file not found")
        return FileResponse(target)

    return app
