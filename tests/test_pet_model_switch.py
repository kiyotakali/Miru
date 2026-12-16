import re
from pathlib import Path

import pytest


@pytest.fixture
def pet_client(tmp_path, monkeypatch):
    import app
    import auth
    import model_library

    monkeypatch.setattr(app.sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(auth, "check_request", lambda req: None)
    monkeypatch.setattr(model_library, "list_models", lambda: [])
    return app.app.test_client()


def test_models_combines_bundled_and_library(pet_client, tmp_path, monkeypatch):
    import model_library

    assets = tmp_path / "assets" / "live2d"
    for folder, filename in [("Hiyori", "Hiyori.model3.json"),
                             ("Other pet", "pet #1.model.json")]:
        directory = assets / folder
        directory.mkdir(parents=True)
        (directory / filename).write_text("{}")
    (assets / "Not a model").mkdir()
    (assets / "stray.model3.json").write_text("{}")
    monkeypatch.setattr(model_library, "list_models", lambda: [
        {"id": "local", "name": "Local", "local_path": "models\\My pet\\a.model3.json",
         "source_url": "https://example.com/ignored"},
        {"id": "remote", "name": "Remote", "source_url": "https://example.com/model.json"},
        {"id": "missing", "name": "Missing"},
    ])
    response = pet_client.get("/api/pet/models")
    assert response.status_code == 200
    assert response.get_json() == {"models": [
        {"id": "hiyori-bundled", "name": "Hiyori", "source": "bundled",
         "url": "/assets/live2d/Hiyori/Hiyori.model3.json"},
        {"id": "bundled:Other pet", "name": "Other pet", "source": "bundled",
         "url": "/assets/live2d/Other%20pet/pet%20%231.model.json"},
        {"id": "local", "name": "Local", "source": "library",
         "url": "/data/models/My%20pet/a.model3.json"},
        {"id": "remote", "name": "Remote", "source": "library",
         "url": "https://example.com/model.json"},
    ]}


def test_models_missing_assets_and_empty_library(pet_client):
    response = pet_client.get("/api/pet/models")
    assert response.status_code == 200
    assert response.get_json() == {"models": []}


def test_models_requires_auth(monkeypatch):
    import app

    monkeypatch.setattr(app, "_client_mode_config", None)
    assert app.app.test_client().get("/api/pet/models").status_code == 401


def test_models_source_tree_base(pet_client, tmp_path, monkeypatch):
    import app

    monkeypatch.delattr(app.sys, "_MEIPASS")
    monkeypatch.setattr(app, "__file__", str(tmp_path / "app.py"))
    directory = tmp_path / "assets" / "live2d" / "Source"
    directory.mkdir(parents=True)
    (directory / "source.model3.json").write_text("{}")
    assert pet_client.get("/api/pet/models").get_json()["models"][0]["id"] == "bundled:Source"


def test_pet_toolbar_hide_and_switch_controls():
    html = (Path(__file__).resolve().parents[1] / "templates" / "pet.html").read_text()
    assert re.search(r'<button[^>]*class="pet-close-btn"[^>]*onclick="petHideWindow\(\)"[^>]*title="Hide pet"', html)
    assert 'onclick="petToggleModelPicker()" title="Switch model"' in html
    assert 'class="pet-exit-btn" onclick="petShutdown()"' in html
    assert "fetch('/api/pet/models'" in html
    assert "'miru_pet_model_' + _petUserScope()" in html
    assert "'miru_pet_layout_' + (modelId || _lastModelId || BUNDLED_MODEL_ID)" in html
    assert "No models available" in html
    assert "Failed to load model" in html
