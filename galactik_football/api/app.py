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

With `api.auth.enabled`, every route except /api/health needs `Authorization: Bearer <token>`
(a Supabase access token from the app) and each user sees only their own matches. Matches
uploaded before sign-in existed (no owner) stay visible to every signed-in user.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse

from galactik_football.api.auth import AuthError, User, Verifier, supabase_verifier
from galactik_football.api.jobs import DONE, JobStore, Runner, Worker
from galactik_football.core.config import PROJECT_ROOT, load_config

VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}
SERVE_EXT = {".mp4", ".json", ".md", ".png", ".jpg"}


ANONYMOUS = User(id="", email="")


def create_app(
    store: JobStore | None = None,
    runner: Runner | None = None,
    start_worker: bool = True,
    verifier: Verifier | None = None,
    auth_enabled: bool | None = None,
) -> FastAPI:
    cfg = load_config()["api"]
    acfg = cfg.get("auth") or {}
    if auth_enabled is None:
        auth_enabled = bool(acfg.get("enabled"))
    if auth_enabled and verifier is None:
        verifier = supabase_verifier(acfg["supabase_url"], acfg.get("required_app"))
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

    def current_user(authorization: str | None = Header(default=None)) -> User:
        if not auth_enabled:
            return ANONYMOUS
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "sign in required")
        try:
            return verifier(authorization.split(" ", 1)[1].strip())  # type: ignore[misc]
        except AuthError:
            raise HTTPException(401, "sign in required") from None

    # Browsers play <video> / load <img> without our Authorization header, so each job carries a
    # short-lived signed query ("media") that unlocks only that job's output files.
    media_key = secrets.token_bytes(32)
    media_ttl = int(cfg.get("media_link_ttl_s", 6 * 3600))

    def media_sig(job_id: str, exp: int) -> str:
        return hmac.new(media_key, f"{job_id}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]

    def job_out(job: Any) -> dict[str, Any]:
        d = job.to_json()
        exp = int(time.time()) + media_ttl
        d["media"] = f"exp={exp}&sig={media_sig(job.id, exp)}"
        return d

    def visible(job: Any, user: User) -> bool:
        owner = (job.options or {}).get("owner_id")
        return not auth_enabled or not owner or owner == user.id

    def job_or_404(job_id: str, user: User = ANONYMOUS) -> Any:
        try:
            job = store.get(job_id)
        except KeyError:
            raise HTTPException(404, "job not found") from None
        if not visible(job, user):
            raise HTTPException(404, "job not found")  # same answer: do not reveal it exists
        return job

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
        user: User = Depends(current_user),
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
            "owner_id": user.id or None, "owner_email": user.email or None,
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
        return job_out(job)

    @app.get("/api/jobs")
    def list_jobs(user: User = Depends(current_user)) -> list[dict[str, Any]]:
        return [job_out(j) for j in store.list() if visible(j, user)]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str, user: User = Depends(current_user)) -> dict[str, Any]:
        return job_out(job_or_404(job_id, user))

    @app.delete("/api/jobs/{job_id}", status_code=204)
    def delete_job(job_id: str, user: User = Depends(current_user)) -> None:
        job = job_or_404(job_id, user)
        if auth_enabled and (job.options or {}).get("owner_id") != user.id:
            raise HTTPException(403, "only the owner can delete a match")
        store.delete(job_id)

    def done_output(job_id: str, user: User) -> Path:
        if job_or_404(job_id, user).status != DONE:
            raise HTTPException(409, "job not finished yet")
        return store.output_dir(job_id)

    @app.get("/api/jobs/{job_id}/stats")
    def get_stats(job_id: str, user: User = Depends(current_user)) -> Any:
        return json.loads((done_output(job_id, user) / "stats.json").read_text(encoding="utf-8"))

    @app.get("/api/jobs/{job_id}/report/{lang}", response_class=PlainTextResponse)
    def get_report(job_id: str, lang: str, user: User = Depends(current_user)) -> str:
        if lang not in ("ar", "en"):
            raise HTTPException(404, "lang must be ar or en")
        path = done_output(job_id, user) / f"report_{lang}.md"
        if not path.exists():
            raise HTTPException(404, "report not available")
        return path.read_text(encoding="utf-8")

    @app.get("/api/jobs/{job_id}/files/{file_path:path}")
    def get_file(
        job_id: str,
        file_path: str,
        authorization: str | None = Header(default=None),
        exp: int | None = Query(default=None),
        sig: str | None = Query(default=None),
    ) -> FileResponse:
        signed = (
            exp is not None
            and sig is not None
            and exp >= time.time()
            and hmac.compare_digest(sig, media_sig(job_id, exp))
        )
        if signed:
            try:
                job = store.get(job_id)  # the signature already names this one job
            except KeyError:
                raise HTTPException(404, "job not found") from None
            if job.status != DONE:
                raise HTTPException(409, "job not finished")
            out = store.output_dir(job_id).resolve()
        else:
            out = done_output(job_id, current_user(authorization)).resolve()
        target = (out / file_path).resolve()
        if out not in target.parents or target.suffix.lower() not in SERVE_EXT:
            raise HTTPException(404, "file not found")
        if not target.is_file():
            raise HTTPException(404, "file not found")
        return FileResponse(target)

    return app
