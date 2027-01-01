import hashlib
from io import BytesIO

import pytest
from fastapi.testclient import TestClient

from music_discovery import config, model_store, settings
from music_discovery.embed import resolve_device
from music_discovery.server import create_app
from music_discovery.settings import load_settings, model_status, save_settings


class FakeEngine:
    device = "fake"
    _model = None
    _matrix = None

    def search(self, query, top=20, include_lyrics=False, descriptions=None):
        return []


def test_device_resolution():
    assert resolve_device("auto", True) == "cuda"
    assert resolve_device("auto", False) == "cpu"
    assert resolve_device("cpu", True) == "cpu"
    assert resolve_device("cuda", False) == "cpu"


def test_settings_roundtrip_hides_key(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "model_cache_dir", lambda: tmp_path)
    save_settings({"device": "cpu", "meta_api_key": "secret-key"}, tmp_path)
    assert load_settings(tmp_path)["device"] == "cpu"

    client = TestClient(create_app(engine=FakeEngine(), db_path=tmp_path / "index" / "library.db"))
    got = client.get("/api/settings").json()
    assert got["meta_configured"] is True
    assert "secret-key" not in str(got)
    assert got["model"]["downloaded"] is False

    assert client.post("/api/settings", json={"device": "bogus"}).status_code == 422
    posted = client.post("/api/settings", json={"device": "cuda"}).json()
    assert posted["device"] == "cuda"


def test_model_status_rejects_incomplete_snapshot(tmp_path):
    snapshot = (
        tmp_path / ("models--" + config.PRIMARY_MODEL_ID.replace("/", "--"))
        / "snapshots" / config.PRIMARY_MODEL_REVISION
    )
    snapshot.mkdir(parents=True)
    (snapshot / "pytorch_model.bin").write_bytes(b"x" * 200)
    small = model_status(tmp_path)
    assert small["downloaded"] is False  # tiny file is not a real checkpoint

    with (snapshot / "pytorch_model.bin").open("wb") as f:
        f.truncate(776444665)
    assert not model_status(tmp_path)["downloaded"]


@pytest.mark.parametrize("response_code", [200, 206])
def test_resume_and_verify(tmp_path, monkeypatch, response_code):
    data = b"checkpoint"
    monkeypatch.setattr(model_store, "FILES", {"model.bin": (10, hashlib.sha256(data).hexdigest())})
    folder = model_store.snapshot(tmp_path)
    folder.mkdir(parents=True)
    part = folder / "model.bin.part"
    part.write_bytes(data[:3])
    assert model_status(tmp_path)["downloaded_bytes"] == 3

    def fetch(req, timeout):
        assert req.get_header("Range") == "bytes=3-"
        response = BytesIO(data[3:] if response_code == 206 else data)
        response.status = response_code
        response.headers = {"Content-Range": "bytes 3-9/10"}
        return response

    monkeypatch.setattr(model_store, "urlopen", fetch)
    model_store.download(tmp_path)
    assert model_status(tmp_path)["downloaded"]
    assert not part.exists()
    (folder / "model.bin").replace(part)
    part.write_bytes(b"corruption")
    with pytest.raises(ValueError, match="Checksum"):
        model_store.download(tmp_path)
    assert not model_status(tmp_path)["downloaded"]
    assert not part.exists()


def test_no_implicit_download(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "model_cache_dir", lambda: tmp_path)
    client = TestClient(create_app(db_path=tmp_path / "library.db", require_model_download=True))
    for endpoint, body in [("search", {"query": "slow"}), ("setup/index", {"root": str(tmp_path)}),
                           ("refine", {"query": "slow", "track_id": 1})]:
        assert client.post(f"/api/{endpoint}", json=body).status_code == 409
