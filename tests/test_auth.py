"""Sign-in on the API: token checks and one user's matches hidden from another."""

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from galactik_football.api import auth as auth_mod
from galactik_football.api.app import create_app
from galactik_football.api.auth import AuthError, User
from galactik_football.api.jobs import JobStore
from tests.test_api import fake_runner


def fake_verifier(token: str) -> User:
    if token == "alice":
        return User("u-alice", "alice@example.com")
    if token == "bob":
        return User("u-bob", "bob@example.com")
    raise AuthError("bad")


@pytest.fixture
def client(tmp_path):
    store = JobStore(tmp_path / "jobs")
    app = create_app(
        store=store,
        runner=fake_runner,
        start_worker=False,
        verifier=fake_verifier,
        auth_enabled=True,
    )
    return TestClient(app), app.state.worker


def h(token):
    return {"Authorization": f"Bearer {token}"}


def test_sign_in_required_except_health(client):
    c, _ = client
    assert c.get("/api/health").status_code == 200
    assert c.get("/api/jobs").status_code == 401
    assert c.get("/api/jobs", headers=h("nobody")).status_code == 401
    assert c.get("/api/jobs", headers=h("alice")).json() == []


def test_each_user_sees_only_their_matches(client):
    c, worker = client
    r = c.post("/api/jobs", files={"video": ("m.mp4", b"v", "video/mp4")}, headers=h("alice"))
    job = r.json()
    assert job["options"]["owner_id"] == "u-alice"
    worker.run_one(job["id"])
    assert [j["id"] for j in c.get("/api/jobs", headers=h("alice")).json()] == [job["id"]]
    assert c.get("/api/jobs", headers=h("bob")).json() == []
    for path in ("", "/stats", "/report/ar", "/files/annotated_web.mp4"):
        assert c.get(f"/api/jobs/{job['id']}{path}", headers=h("bob")).status_code == 404
        assert c.get(f"/api/jobs/{job['id']}{path}", headers=h("alice")).status_code == 200
    assert c.delete(f"/api/jobs/{job['id']}", headers=h("bob")).status_code == 404
    assert c.delete(f"/api/jobs/{job['id']}", headers=h("alice")).status_code == 204


def _token(key, **claims):
    base = {"sub": "u1", "email": "a@b.c", "aud": "authenticated", "exp": int(time.time()) + 60}
    return jwt.encode({**base, **claims}, key, algorithm="ES256", headers={"kid": "k1"})


def test_supabase_verifier_checks_signature_and_app(monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    other = ec.generate_private_key(ec.SECP256R1())

    class FakeJWKS:
        def __init__(self, *a, **k):
            pass

        def get_signing_key_from_jwt(self, token):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setattr(auth_mod.jwt, "PyJWKClient", FakeJWKS)
    verify = auth_mod.supabase_verifier("https://x.supabase.co", "galactik-football")
    ok = _token(key, user_metadata={"app": "galactik-football"})
    assert verify(ok) == User("u1", "a@b.c")
    # account first made by another app, then signed in from ours (flag added)
    assert verify(_token(key, user_metadata={"app": "elabd", "galactik_football": True}))
    with pytest.raises(AuthError):  # account made by another app on the shared project
        verify(_token(key, user_metadata={}))
    with pytest.raises(AuthError):  # signed by someone else
        verify(_token(other, user_metadata={"app": "galactik-football"}))
    with pytest.raises(AuthError):  # expired long ago
        verify(_token(key, user_metadata={"app": "galactik-football"}, exp=int(time.time()) - 600))
    # laptop clock a minute behind: token "issued in the future" is still fine
    early = _token(key, user_metadata={"app": "galactik-football"}, iat=int(time.time()) + 70)
    assert verify(early).id == "u1"


def test_signed_media_link_opens_only_that_jobs_files(client):
    """Browsers load <video>/<img> without the header: the job's signed query unlocks its files."""
    c, worker = client

    def up(token):
        files = {"video": ("m.mp4", b"v", "video/mp4")}
        return c.post("/api/jobs", files=files, headers=h(token)).json()

    mine, other = up("alice"), up("bob")
    for j in (mine, other):
        worker.run_one(j["id"])
    media = c.get(f"/api/jobs/{mine['id']}", headers=h("alice")).json()["media"]
    url = f"/api/jobs/{mine['id']}/files/annotated_web.mp4"
    assert c.get(url).status_code == 401  # no header, no signature
    assert c.get(f"{url}?{media}").status_code == 200
    assert c.get(f"/api/jobs/{other['id']}/files/annotated_web.mp4?{media}").status_code == 401
    exp = media.split("&")[0]
    assert c.get(f"{url}?{exp}&sig=0000").status_code == 401
    assert c.get(f"/api/jobs/{mine['id']}/stats?{media}").status_code == 401  # files only
    past = int(time.time()) - 10
    assert c.get(f"{url}?exp={past}&sig={media.split('sig=')[1]}").status_code == 401
