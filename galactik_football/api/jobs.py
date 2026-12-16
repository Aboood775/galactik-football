"""Job store + background worker for uploaded matches.

One job = one folder under data/jobs/<id>/ with:
  job.json           status, progress, options, error, outputs
  input.<ext>        the uploaded video
  output/            everything the pipeline writes (+ *_web.mp4, report_*.md)

The worker is a single background thread: the analysis is CPU-bound, one match at a time is
the most a laptop can do. The queue interface (submit / runner) is small on purpose so it can be
swapped for arq + Redis on a server without touching the API.
"""

from __future__ import annotations

import json
import logging
import queue
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

QUEUED, RUNNING, DONE, FAILED = "queued", "running", "done", "failed"

# share of the progress bar given to each pipeline stage
STAGE_SPAN = {"detect": (0.0, 0.80), "draw": (0.80, 0.93), "finalize": (0.93, 1.0)}

ProgressFn = Callable[[str, int, int], None]
Runner = Callable[["Job", Path, ProgressFn], dict[str, Any]]


@dataclass
class Job:
    id: str
    filename: str
    options: dict[str, Any]
    status: str = QUEUED
    stage: str = "queued"
    progress: float = 0.0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    error: str | None = None
    summary: dict[str, Any] = field(default_factory=dict)
    outputs: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


class JobStore:
    """Jobs on disk; safe to use from the API thread and the worker thread."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def dir(self, job_id: str) -> Path:
        if not job_id.isalnum():  # ids are uuid hex: blocks path tricks like ../
            raise KeyError(job_id)
        return self.root / job_id

    def output_dir(self, job_id: str) -> Path:
        return self.dir(job_id) / "output"

    def create(self, filename: str, options: dict[str, Any]) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], filename=filename, options=options)
        self.dir(job.id).mkdir(parents=True)
        self._write(job)
        return job

    def input_path(self, job: Job) -> Path:
        return self.dir(job.id) / ("input" + Path(job.filename).suffix.lower())

    def get(self, job_id: str) -> Job:
        path = self.dir(job_id) / "job.json"
        if not path.exists():
            raise KeyError(job_id)
        with self._lock:
            return Job(**json.loads(path.read_text(encoding="utf-8")))

    def list(self) -> list[Job]:
        jobs = []
        for p in self.root.glob("*/job.json"):
            try:
                jobs.append(self.get(p.parent.name))
            except (KeyError, json.JSONDecodeError, TypeError):
                continue
        return sorted(jobs, key=lambda j: -j.created_at)

    def update(self, job_id: str, **fields: Any) -> Job:
        job = self.get(job_id)
        for k, v in fields.items():
            setattr(job, k, v)
        job.updated_at = time.time()
        self._write(job)
        return job

    def delete(self, job_id: str) -> None:
        shutil.rmtree(self.dir(job_id), ignore_errors=True)

    def _write(self, job: Job) -> None:
        path = self.dir(job.id) / "job.json"
        tmp = path.with_suffix(".tmp")
        with self._lock:
            tmp.write_text(json.dumps(job.to_json(), indent=1), encoding="utf-8")
            tmp.replace(path)


class Worker:
    """Single background thread that runs queued jobs one by one."""

    def __init__(self, store: JobStore, runner: Runner) -> None:
        self.store = store
        self.runner = runner
        self._q: queue.Queue[str] = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="match-worker", daemon=True)

    def start(self) -> None:
        # a server restart interrupts running jobs: mark them failed, re-queue the queued ones
        for job in reversed(self.store.list()):
            if job.status == RUNNING:
                self.store.update(job.id, status=FAILED, error="interrupted by a server restart")
            elif job.status == QUEUED:
                self._q.put(job.id)
        self._thread.start()

    def submit(self, job_id: str) -> None:
        self._q.put(job_id)

    def pending(self) -> int:
        return self._q.qsize()

    def _loop(self) -> None:
        while True:
            job_id = self._q.get()
            try:
                self.run_one(job_id)
            finally:
                self._q.task_done()

    def run_one(self, job_id: str) -> None:
        try:
            job = self.store.update(job_id, status=RUNNING, stage="starting", progress=0.0)
        except KeyError:
            return  # deleted while queued
        last = {"t": 0.0}

        def progress(stage: str, done: int, total: int) -> None:
            lo, hi = STAGE_SPAN.get(stage, (0.0, 1.0))
            frac = lo + (hi - lo) * (done / total if total else 1.0)
            now = time.time()
            if now - last["t"] > 1.0 or done == total:  # don't hammer the disk
                last["t"] = now
                self.store.update(job_id, stage=stage, progress=round(frac, 3))

        try:
            result = self.runner(job, self.store.dir(job_id), progress)
            self.store.update(
                job_id,
                status=DONE,
                stage="done",
                progress=1.0,
                summary=result.get("summary", {}),
                outputs=result.get("outputs", []),
            )
        except Exception as e:  # keep the worker alive, report the failure on the job
            log.exception("job %s failed", job_id)
            self.store.update(
                job_id, status=FAILED, stage="failed", error=str(e) or type(e).__name__
            )
