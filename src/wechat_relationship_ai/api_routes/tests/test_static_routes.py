from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.static_routes import StaticRouteDeps, register_static_routes


def make_client(web_dir: Path) -> TestClient:
    app = FastAPI()
    register_static_routes(app, StaticRouteDeps(web_dir=web_dir))
    return TestClient(app)


def test_index_requires_legacy_frontend(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("<main>dashboard</main>", encoding="utf-8")

    response = make_client(web_dir).get("/")

    assert response.status_code == 404
    assert response.json()["detail"] == "web/legacy/index.html not found"


def test_index_serves_legacy_entry_even_when_dist_exists(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    (web_dir / "dist").mkdir(parents=True)
    (web_dir / "legacy").mkdir()
    (web_dir / "legacy" / "index.html").write_text("<main>legacy</main>", encoding="utf-8")
    (web_dir / "dist" / "index.html").write_text("<main>refactor</main>", encoding="utf-8")

    response = make_client(web_dir).get("/")

    assert response.status_code == 200
    assert response.text == "<main>legacy</main>"


def test_refactor_serves_dist_index_entry(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    (web_dir / "dist").mkdir(parents=True)
    (web_dir / "dist" / "index.html").write_text("<main>refactor</main>", encoding="utf-8")

    response = make_client(web_dir).get("/refactor")

    assert response.status_code == 200
    assert response.text == "<main>refactor</main>"


def test_refactor_keeps_legacy_dist_refactor_fallback(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    (web_dir / "dist").mkdir(parents=True)
    (web_dir / "dist" / "refactor.html").write_text("<main>refactor</main>", encoding="utf-8")

    response = make_client(web_dir).get("/refactor")

    assert response.status_code == 200
    assert response.text == "<main>refactor</main>"


def test_legacy_serves_archived_index_even_when_dist_exists(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    (web_dir / "dist").mkdir(parents=True)
    (web_dir / "legacy").mkdir()
    (web_dir / "legacy" / "index.html").write_text("<main>legacy</main>", encoding="utf-8")
    (web_dir / "dist" / "index.html").write_text("<main>refactor</main>", encoding="utf-8")

    response = make_client(web_dir).get("/legacy")

    assert response.status_code == 200
    assert response.text == "<main>legacy</main>"


def test_index_returns_404_when_index_missing(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    web_dir.mkdir()

    response = make_client(web_dir).get("/")

    assert response.status_code == 404
    assert response.json()["detail"] == "web/legacy/index.html not found"


def test_static_mount_serves_web_assets(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("index", encoding="utf-8")
    (web_dir / "legacy").mkdir()
    (web_dir / "legacy" / "app.js").write_text("window.app = true;", encoding="utf-8")

    response = make_client(web_dir).get("/static/legacy/app.js")

    assert response.status_code == 200
    assert response.text == "window.app = true;"
