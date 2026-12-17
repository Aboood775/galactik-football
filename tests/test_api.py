import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from galactik_football.api.app import create_app
from galactik_football.api.jobs import DONE, FAILED, JobStore, Worker


def fake_runner(job, job_dir: Path, progress):
    out = job_dir / "output"
    (out / "heatmaps").mkdir(parents=True)
    progress("detect", 5, 10)
    (out / "stats.json").write_text(json.dumps({"possession": {"team_0": 60.0}}), "utf-8")
    (out / "report_ar.md").write_text("## ملخص الماتش", "utf-8")
    (out / "annotated_web.mp4").write_bytes(b"\x00")
    (out / "heatmaps" / "team_0.png").write_bytes(b"\x89PNG")
    progress("finalize", 3, 3)
    return {"summary": {"frames": 10}, "outputs": ["annotated_web.mp4", "stats.json"]}


def broken_runner(job, job_dir, progress):
    raise RuntimeError("video could not be read")


@pytest.fixture
def client(tmp_path):
    store = JobStore(tmp_path / "jobs")
    app = create_app(store=store, runner=fake_runner, start_worker=False, auth_enabled=False)
    return TestClient(app), store, app.state.worker


def upload(c, name="match.mp4", **form):
    return c.post("/api/jobs", files={"video": (name, b"fakevideo", "video/mp4")}, data=form)


def test_upload_queues_a_job_and_rejects_bad_input(client):
    c, store, _ = client
    r = upload(c, pitch="five_a_side", stride="3", team_a="الصقور", team_b="النجوم")
    assert r.status_code == 201
    job = r.json()
    assert job["status"] == "queued" and job["options"]["pitch"] == "five_a_side"
    assert job["options"]["team_names"] == ["الصقور", "النجوم"]
    assert store.input_path(store.get(job["id"])).read_bytes() == b"fakevideo"
    assert upload(c, name="notes.txt").status_code == 400
    assert upload(c, pitch="moon").status_code == 400
    assert upload(c, stride="9").status_code == 400
    assert [j["id"] for j in c.get("/api/jobs").json()] == [job["id"]]


def test_results_only_after_done_then_served(client):
    c, _, worker = client
    job_id = upload(c).json()["id"]
    assert c.get(f"/api/jobs/{job_id}/stats").status_code == 409  # not finished
    worker.run_one(job_id)
    job = c.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == DONE and job["progress"] == 1.0 and job["summary"] == {"frames": 10}
    assert c.get(f"/api/jobs/{job_id}/stats").json()["possession"]["team_0"] == 60.0
    assert c.get(f"/api/jobs/{job_id}/report/ar").text.startswith("## ملخص")
    assert c.get(f"/api/jobs/{job_id}/report/en").status_code == 404
    assert c.get(f"/api/jobs/{job_id}/files/heatmaps/team_0.png").status_code == 200
    assert c.get(f"/api/jobs/{job_id}/files/annotated_web.mp4").status_code == 200


def test_files_cannot_escape_the_job_folder(client):
    c, _, worker = client
    job_id = upload(c).json()["id"]
    worker.run_one(job_id)
    for bad in ("../job.json", "..%2Fjob.json", "../input.mp4", "stats.txt"):
        assert c.get(f"/api/jobs/{job_id}/files/{bad}").status_code == 404
    assert c.get("/api/jobs/..%2F..%2Fsecret").status_code == 404


def test_failed_job_keeps_the_error_and_worker_survives(tmp_path):
    store = JobStore(tmp_path)
    job = store.create("a.mp4", {})
    Worker(store, broken_runner).run_one(job.id)
    failed = store.get(job.id)
    assert failed.status == FAILED and "could not be read" in failed.error


def test_restart_marks_running_jobs_failed_and_requeues_queued(tmp_path):
    store = JobStore(tmp_path)
    running, queued = store.create("a.mp4", {}), store.create("b.mp4", {})
    store.update(running.id, status="running")
    w = Worker(store, fake_runner)
    w.start()
    deadline = time.time() + 5
    while store.get(queued.id).status != DONE and time.time() < deadline:
        time.sleep(0.05)
    assert store.get(running.id).status == FAILED
    assert store.get(queued.id).status == DONE


def test_delete_job(client):
    c, store, _ = client
    job_id = upload(c).json()["id"]
    assert c.delete(f"/api/jobs/{job_id}").status_code == 204
    assert c.get(f"/api/jobs/{job_id}").status_code == 404
