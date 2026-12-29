"""Tests für die eigene /docs-Route (Dark-Swagger); ReDoc ist entfernt."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.docs import SWAGGER_FILES, SWAGGER_UI_DIR
from app.main import app

ROOT = Path(__file__).parent.parent

client = TestClient(app)


def test_docs_liefert_swagger_ui_mit_dark_styling() -> None:
    response = client.get("/docs")
    assert response.status_code == 200
    assert "swagger-ui" in response.text
    # Marker des Dark-Stylings (Invert-Filter) muss im HTML eingebettet sein.
    assert "hue-rotate(180deg)" in response.text


def test_docs_laedt_nichts_von_fremden_servern() -> None:
    """T-195: Ein fremdes Skript liefe hier mit vollem Zugriff auf die API."""
    page = client.get("/docs").text
    assert not re.findall(r"(?:https?:)?//[\w.-]+\.\w+", page)

    loaded = re.findall(r'(?:src|href)="([^"]+)"', page)
    assert {path.removeprefix("/docs/") for path in loaded} == SWAGGER_FILES
    for path in loaded:
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("name", ["package.json", "..%2Fvue%2Fpackage.json"])
def test_docs_gibt_nur_die_dateien_der_seite_heraus(name: str) -> None:
    assert (SWAGGER_UI_DIR / "package.json").is_file()
    assert client.get(f"/docs/{name}").status_code == 404


def test_swagger_ui_ist_festgelegt_und_meldet_nichts_nach_aussen() -> None:
    """Das Paket versendet beim Installieren sonst Nutzungsdaten (`@scarf/scarf`)."""
    package = json.loads((ROOT / "dashboard" / "package.json").read_text(encoding="utf-8"))
    assert re.fullmatch(r"\d+\.\d+\.\d+", package["dependencies"]["swagger-ui-dist"])
    assert package["scarfSettings"] == {"enabled": False}


def test_image_enthaelt_die_dateien_der_seite_samt_lizenz() -> None:
    dockerfile = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    source = "/dashboard/node_modules/swagger-ui-dist/"
    for name in {*SWAGGER_FILES, "swagger-ui-bundle.js.LICENSE.txt", "LICENSE", "NOTICE"}:
        assert f"{source}{name}" in dockerfile, name


def test_redoc_ist_entfernt() -> None:
    assert client.get("/redoc").status_code == 404


def test_openapi_schema_bleibt_erreichbar() -> None:
    assert client.get("/openapi.json").status_code == 200
