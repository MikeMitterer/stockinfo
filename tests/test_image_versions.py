"""Mindestversionen von Python und Node: Das Projekt gibt sie vor, das Image folgt ihnen."""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / "docker/Dockerfile").read_text(encoding="utf-8")


def test_das_image_nutzt_die_python_version_aus_requires_python() -> None:
    """Das Laufzeit-Image baut auf der Mindestversion aus `requires-python`.

    Makefile und ruff lesen die Version aus pyproject.toml; das Dockerfile kann
    das nicht und nennt sie ein zweites Mal. Ohne diesen Vergleich bliebe das
    Image beim nächsten Anheben still auf der alten Version (T-152).
    """
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    minimum = project["project"]["requires-python"].removeprefix(">=")
    images = re.findall(r"^FROM python:(\d+\.\d+)-", DOCKERFILE, flags=re.MULTILINE)

    assert images == [minimum]


def test_das_dashboard_im_image_baut_mit_der_node_version_aus_engines() -> None:
    """Die Dashboard-Stufe nutzt die Mindestversion aus `engines` (T-171)."""
    package = json.loads((ROOT / "dashboard/package.json").read_text(encoding="utf-8"))
    minimum = package["engines"]["node"].removeprefix(">=")
    images = re.findall(r"^FROM (?:--\S+ )?node:(\d+)-", DOCKERFILE, flags=re.MULTILINE)

    assert images == [minimum]
