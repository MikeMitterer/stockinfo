"""Profilwechsel mit echten Dateien in einem isolierten Datenverzeichnis."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from stockinfo_plugin import IsinOnlyIdentity, Quote, QuoteRequest

from app.config import Settings
from app.sources_config import load_sources_config
from plugin_api.examples.yaml_file import YamlFileSource

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/sources-profile.sh"
VOLUME_HELPER = ROOT / "scripts/sources-profile-volume.py"
# dev-ports aus .tools/ dieses Checkouts (make setup); es nennt den lokalen Port.
DEV_PORTS_DIR = ROOT / ".tools/bin"


def test_docker_vorgaben_passen_zu_make_up(tmp_path):
    """Volume und Image aus dem Startbefehl gelten auch für den Profilwechsel."""
    makefile = (ROOT / "Makefile").read_text()
    volume_name = re.search(r"^DATA_VOLUME\s+\?=\s+(\S+)$", makefile, re.MULTILINE)
    image_name = re.search(r"^IMAGE_NAME\s+\?=\s+(\S+)$", makefile, re.MULTILINE)
    assert volume_name is not None
    assert image_name is not None
    environment = {**os.environ, "DATABASE_PATH": str(tmp_path / "stockinfo.db")}
    environment.pop("STOCKINFO_VOLUME", None)
    environment.pop("STOCKINFO_IMAGE", None)
    result = subprocess.run(
        ["bash", str(SCRIPT), "--info", "--target", "docker"],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert f"{volume_name.group(1)}:/data/sources.yaml" in result.stdout
    assert f"{image_name.group(1)}:latest" in result.stdout


@pytest.mark.skipif(
    not (DEV_PORTS_DIR / "dev-ports").exists(),
    reason="dev-ports (ProjectTools) nicht in .tools/: make setup",
)
@pytest.mark.parametrize(
    ("target", "expected_port"),
    [("local", "18766"), ("docker", "8123")],
    ids=["lokal-der-dev-server-auf-backend-port", "docker-der-container-auf-port"],
)
def test_show_fragt_den_server_auf_dem_port_seines_ziels(
    tmp_path: Path, target: str, expected_port: str
) -> None:
    """Lokal gilt der Port von `backend` in Procfile.dev (über dev-ports), im Container PORT.

    Beide Werte weichen absichtlich von 8000 und voneinander ab: Mit der
    Vorgabe stimmten zwei Quellen zufällig überein, und der Test bewiese nichts.
    Das echte dev-ports liest das Procfile, kein Nachbau.
    """
    project = tmp_path / "project"
    (project / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, project / "scripts" / SCRIPT.name)
    (project / "Procfile.dev").write_text(
        "backend: env PORT=18766 uvicorn app.main:app --port 18766\n"
    )
    executable_dir = tmp_path / "bin"
    executable_dir.mkdir()
    curl_log = tmp_path / "curl.log"
    fake_curl = executable_dir / "curl"
    fake_curl.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{curl_log}"\nexit 0\n')
    fake_curl.chmod(0o755)
    fake_docker = executable_dir / "docker"
    fake_docker.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = volume ]; then exit 0; fi\n'
        'if [ "$1" = run ]; then printf "quotes: [yaml-file]\\n"; exit 0; fi\n'
        "exit 1\n"
    )
    fake_docker.chmod(0o755)

    environment = {
        **os.environ,
        "PATH": os.pathsep.join([str(executable_dir), str(DEV_PORTS_DIR), os.environ["PATH"]]),
        "PORT": "8123",
        "DATABASE_PATH": str(tmp_path / "data" / "stockinfo.db"),
    }
    script = project / "scripts" / SCRIPT.name

    shown = subprocess.run(
        ["bash", str(script), "--show", "--target", target],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
    )
    info = subprocess.run(
        ["bash", str(script), "--info", "--target", target],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert shown.returncode == 0, shown.stderr
    assert f"http://127.0.0.1:{expected_port}/sources" in curl_log.read_text()
    assert f"127.0.0.1:{expected_port}" in shown.stdout
    assert info.returncode == 0, info.stderr
    plain_info = re.sub(r"\x1b\[[0-9;]*m", "", info.stdout)
    assert re.search(rf"Port\s+=\s+{expected_port}$", plain_info, re.MULTILINE), (
        plain_info
    )


def run_profile(directory: Path, *arguments: str) -> subprocess.CompletedProcess:
    """Führt das Skript ohne Zugriff auf die Betriebsdatenbank aus."""
    return subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=directory,
        env={**os.environ, "DATABASE_PATH": str(directory / "stockinfo.db")},
        capture_output=True,
        text=True,
        timeout=15,
    )


@pytest.mark.parametrize("target", ["local", "docker"])
def test_profile_bleiben_getrennt_und_benutzerdaten_erhalten(tmp_path, target):
    directory = tmp_path / "Mike's data #1"
    directory.mkdir()
    arguments = ("--target", target, "--data-dir", str(directory))
    config = directory / "sources.yaml"
    config.write_text("# Eigene Konfiguration\nquotes: [yfinance]\n")
    original = config.read_bytes()
    for action, suffix in [("--online", "fallback"), ("--yaml", "standalone")]:
        result = run_profile(directory, action, *arguments)
        assert result.returncode == 0, result.stderr + result.stdout
        asset = directory / f"assets-{suffix}.yaml"
        assert (
            asset.read_bytes() == (ROOT / f"examples/assets-{suffix}.yaml").read_bytes()
        )
        settings = yaml.safe_load(config.read_text())
        expected = asset.name
        assert settings["providers"]["yaml-file"]["path"] == expected
        assert settings["quotes"] == (
            ["yfinance", "yaml-file"] if suffix == "fallback" else ["yaml-file"]
        )
        template = yaml.safe_load(
            (ROOT / f"examples/sources-{suffix}.yaml").read_text()
        )
        template["providers"]["yaml-file"]["path"] = expected
        assert settings == template
        loaded = load_sources_config(config, Settings())
        plugin = YamlFileSource(loaded.config_for("yaml-file"))
        assert plugin.configuration_problem() == ""
        quote = plugin.fetch_quote(
            QuoteRequest(identity=IsinOnlyIdentity(isin="DE0001102531"))
        )
        assert isinstance(quote, Quote)
        assert quote.price == 99.42
        assert (
            Path(loaded.config_for("yaml-file")["path"]).read_bytes()
            == asset.read_bytes()
        )
        asset.write_text(asset.read_text() + "\n# Eigener Kursstand\n")
    assert any(
        path.read_bytes() == original for path in directory.glob("sources.yaml.bak*")
    )
    result = run_profile(directory, "--online", *arguments)
    assert result.returncode == 0, result.stderr + result.stdout
    assert (
        (directory / "assets-fallback.yaml")
        .read_text()
        .endswith("# Eigener Kursstand\n")
    )
    assert (
        (directory / "assets-standalone.yaml")
        .read_text()
        .endswith("# Eigener Kursstand\n")
    )


def test_fehlende_eigene_datei_laesst_konfiguration_unberuehrt(tmp_path):
    config = tmp_path / "sources.yaml"
    config.write_text("quotes: [yfinance]\n")
    result = run_profile(tmp_path, "--yaml", "--assets", str(tmp_path / "missing.yaml"))
    assert result.returncode != 0
    assert config.read_text() == "quotes: [yfinance]\n"


def test_docker_kopiert_nicht_ueber_vorhandene_fachdaten(tmp_path):
    source = tmp_path / "custom.yaml"
    source.write_text("# Neue Datei\n")
    volume = tmp_path / "volume"
    volume.mkdir()
    (volume / source.name).write_text("# Bestehende Benutzerdaten\n")
    result = run_profile(
        tmp_path,
        "--yaml",
        "--target",
        "docker",
        "--data-dir",
        str(volume),
        "--assets",
        str(source),
    )
    assert result.returncode != 0
    assert (volume / source.name).read_text() == "# Bestehende Benutzerdaten\n"
    assert not (volume / "sources.yaml").exists()


def fake_command(directory: Path, name: str, body: str) -> None:
    """Legt ein Ersatzprogramm nach `directory/bin`; `run_failing` sucht dort zuerst."""
    executable = directory / "bin" / name
    executable.parent.mkdir(exist_ok=True)
    executable.write_text(f"#!/bin/sh\n{body}\n")
    executable.chmod(0o755)


def run_failing(directory: Path, *arguments: str) -> list[str]:
    """Führt einen Aufruf aus, der abbrechen muss, und prüft die Form der Meldung.

    Returns:
        Die Zeilen der Fehlerausgabe ohne Farben.
    """
    result = subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=directory,
        env={
            **os.environ,
            "PATH": f"{directory / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "DATABASE_PATH": str(directory / "data" / "stockinfo.db"),
            "PORT": "1",
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    lines = re.sub(r"\x1b\[[0-9;]*m", "", result.stderr).splitlines()
    assert result.returncode != 0, result.stdout
    assert lines[0].startswith("  ✗ "), lines
    assert [line for line in lines if "✗" in line] == lines[:1], "genau ein Abbruch"
    assert re.match(r" {6}[^:]+: \S", lines[-1]), f"kein nächster Befehl: {lines}"
    assert "Usage" not in result.stdout
    return lines


@pytest.mark.parametrize(
    ("arguments", "reason", "command"),
    [
        (("--target",), "--target braucht", "--show --target docker"),
        (("--target", "mond"), "'mond'", "--show --target docker"),
        (("--assets",), "--assets braucht", "--yaml --assets"),
        (("--data-dir",), "--data-dir braucht", "--data-dir /mnt/user/appdata/stockinfo"),
        (("--volume",), "--volume braucht", "--volume stockinfo-data"),
        (("--show", "--volume", "x"), "nur für Docker", "--target docker --volume x"),
        (("--show", "--target", "docker", "--volume", "a b"), "a b", "--volume stockinfo-data"),
        (("--quatsch",), "--quatsch", "--help"),
        (("--target", "docker"), "was geschehen soll", "--help"),
        (("--yaml",), "gibt es nicht", "make dev-up"),
        (("--yaml", "--data-dir", "fehlt"), "gibt es nicht", "mkdir -p"),
        (("--yaml", "--target", "docker", "--data-dir", "fehlt"), "gibt es nicht", "docker inspect"),
        (("--yaml", "--data-dir", ".", "--assets", "fehlt.yaml"), "fehlt.yaml", "--yaml --data-dir ."),
        (("--yaml", "--target", "docker", "--assets", "fehlt.yaml"), "fehlt.yaml", "--yaml --target docker"),
    ],
)
def test_ein_falscher_aufruf_nennt_grund_und_naechsten_befehl(
    tmp_path, arguments, reason, command
):
    lines = run_failing(tmp_path, *arguments)

    assert reason in lines[0]
    assert command in lines[-1]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("command", "failing_for", "arguments"),
    [
        ("cp", "assets-standalone.yaml", ("--data-dir", ".")),
        ("cp", "sources.yaml.bak", ("--data-dir", ".")),
        ("cp", "neben.yaml", ("--data-dir", ".", "--assets", "eigene/neben.yaml")),
        ("mktemp", "sources.yaml.bak", ("--data-dir", ".")),
        ("mktemp", "sources.yaml.tmp", ("--data-dir", ".")),
        ("mv", "sources.yaml", ("--data-dir", ".")),
        ("mktemp", "stockinfo-profile", ("--target", "docker")),
        ("cp", "stockinfo-profile", ("--target", "docker")),
        ("mktemp", "sources.yaml.tmp", ("--target", "docker")),
    ],
)
def test_ein_schreibfehler_schaltet_nicht_um(tmp_path, command, failing_for, arguments):
    """Jeder Schritt scheitert einmal; die bisherige Konfiguration bleibt stehen."""
    config = tmp_path / "sources.yaml"
    config.write_text("quotes: [yfinance]\n")
    (tmp_path / "eigene").mkdir()
    (tmp_path / "eigene/neben.yaml").write_text("# Eigene Daten\n")
    real = shutil.which(command)
    fake_command(
        tmp_path,
        command,
        f'case "$*" in *{failing_for}*) echo "{command}: Platte voll" >&2; exit 1 ;; esac\nexec {real} "$@"',
    )

    lines = run_failing(tmp_path, "--yaml", *arguments)

    assert "Nicht umgeschaltet" in lines[0]
    assert f"      {command}: Platte voll" in lines
    assert config.read_text() == "quotes: [yfinance]\n"
    assert not list(tmp_path.glob("sources.yaml.tmp.*"))


@pytest.mark.parametrize("action", ["--yaml", "--show"])
@pytest.mark.parametrize(
    ("message", "command"),
    [
        ("Error response from daemon: No such image: x", "docker pull mangolila/stockinfo:latest"),
        ("Cannot connect to the Docker daemon", "docker info"),
    ],
)
def test_ein_docker_fehler_nennt_den_passenden_befehl(tmp_path, action, message, command):
    fake_command(tmp_path, "docker", f'[ "$1" = volume ] && exit 0\necho "{message}" >&2\nexit 125')

    lines = run_failing(tmp_path, action, "--target", "docker")

    assert "stockinfo-data" in lines[0]
    assert lines[-1].endswith(f": {command}")


def test_show_unterscheidet_fehlendes_volume_und_stoerung(tmp_path):
    fake_command(tmp_path, "docker", 'echo "Cannot connect to the Docker daemon" >&2; exit 1')
    assert "konnte nicht geprüft werden" in run_failing(tmp_path, "--show", "--target", "docker")[0]

    # Wortlaut von Docker 29, gemessen am 2026-12-29; ältere Fassungen schreiben „No“.
    fake_command(
        tmp_path, "docker", 'echo "Error response from daemon: get x: no such volume" >&2; exit 1'
    )
    result = subprocess.run(
        ["bash", str(SCRIPT), "--show", "--target", "docker"],
        env={**os.environ, "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "PORT": "1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "kein Docker-Volume" in result.stdout


@pytest.mark.parametrize("target", [("--data-dir", "."), ("--target", "docker")])
def test_fachdaten_duerfen_nicht_wie_die_konfiguration_heissen(tmp_path, target):
    (tmp_path / "eigene").mkdir()
    (tmp_path / "eigene/sources.yaml").write_text("# Eigene Daten\n")

    lines = run_failing(tmp_path, "--yaml", *target, "--assets", "eigene/sources.yaml")

    assert "neu-sources.yaml" in lines[-1]
    assert not (tmp_path / "sources.yaml").exists()


def test_der_genannte_befehl_loest_eine_namensgleiche_fachdatei(tmp_path):
    """Der Befehl wird kopiert und ausgeführt; der Pfad hat Leerzeichen und Apostroph."""
    directory = tmp_path / "Mike's data"
    (directory / "eigene").mkdir(parents=True)
    source = directory / "eigene/fach.yaml"
    source.write_bytes((ROOT / "examples/assets-standalone.yaml").read_bytes())
    (directory / "fach.yaml").write_text("# Bestehende Daten\n")

    lines = run_failing(directory, "--yaml", "--data-dir", str(directory), "--assets", str(source))
    assert not (directory / "sources.yaml").exists()

    command = lines[-1].split(": ", 1)[1]
    repeated = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=15)

    assert repeated.returncode == 0, repeated.stderr
    settings = yaml.safe_load((directory / "sources.yaml").read_text())
    assert settings["providers"]["yaml-file"]["path"] == "neu-fach.yaml"
    assert (directory / "fach.yaml").read_text() == "# Bestehende Daten\n"


@pytest.mark.parametrize("arguments", [(), ("--help",), ("--info",)])
def test_auskunft_schreibt_keine_dateien(tmp_path, arguments):
    result = run_profile(tmp_path, *arguments)
    assert result.returncode == 0, result.stderr
    assert result.stdout
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("target", ["local", "docker"])
def test_eigene_datei_wird_neben_die_konfiguration_kopiert(tmp_path, target):
    source = tmp_path / "custom.yaml"
    source.write_bytes((ROOT / "examples/assets-fallback.yaml").read_bytes())
    volume = tmp_path / "volume"
    volume.mkdir()
    result = run_profile(
        tmp_path,
        "--online",
        "--target",
        target,
        "--data-dir",
        str(volume),
        "--assets",
        str(source),
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert (volume / source.name).read_bytes() == source.read_bytes()
    settings = yaml.safe_load((volume / "sources.yaml").read_text())
    assert settings["providers"]["yaml-file"]["path"] == "custom.yaml"


def test_absolute_altpfade_bleiben_gueltig(tmp_path):
    asset = ROOT / "examples/assets-fallback.yaml"
    config = tmp_path / "sources.yaml"
    config.write_text(
        yaml.safe_dump({"providers": {"yaml-file": {"path": str(asset)}}})
    )
    loaded = load_sources_config(config, Settings())
    assert loaded.config_for("yaml-file")["path"] == str(asset)
    assert YamlFileSource(loaded.config_for("yaml-file")).configuration_problem() == ""


@pytest.mark.parametrize(
    ("extra_arguments", "volume_name"),
    [((), "stockinfo-data"), (("--volume", "other-volume"), "other-volume")],
)
@pytest.mark.parametrize(
    ("action", "expected_quotes", "asset_name"),
    [
        ("--yaml", ["yaml-file"], "assets-standalone.yaml"),
        ("--online", ["yfinance", "yaml-file"], "assets-fallback.yaml"),
    ],
)
def test_docker_vorgabe_schreibt_vor_dem_start_ins_benannte_volume(
    tmp_path, extra_arguments, volume_name, action, expected_quotes, asset_name
):
    """Ein falscher Host-Pfad darf nicht als erfolgreicher Docker-Wechsel gelten."""
    volume = tmp_path / "volume"
    volume.mkdir()
    config = volume / "sources.yaml"
    config.write_text("# Eigene Konfiguration\nquotes: [yfinance]\n")
    original = config.read_bytes()
    executable_dir = tmp_path / "bin"
    executable_dir.mkdir()
    fake_docker = executable_dir / "docker"
    fake_docker.write_text(
        "#!/usr/bin/env python3\n"
        "import os, subprocess, sys\n"
        "arguments = sys.argv[1:]\n"
        "assert arguments[:2] == ['run', '--rm']\n"
        "mounts = [arguments[index + 1] for index, value in enumerate(arguments[:-1]) if value == '--mount']\n"
        "assert 'type=volume,src=' + os.environ['PROFILE_TEST_VOLUME_NAME'] + ',dst=/data' in mounts\n"
        "input_mount = next(value for value in mounts if ',dst=/input,readonly' in value)\n"
        "input_dir = input_mount.split('src=', 1)[1].split(',dst=', 1)[0]\n"
        "helper_arguments = arguments[arguments.index('/profile-volume.py') + 1:]\n"
        "helper_arguments[1:3] = [input_dir, os.environ['PROFILE_TEST_VOLUME_DIR']]\n"
        "raise SystemExit(subprocess.call([sys.executable, os.environ['PROFILE_TEST_VOLUME_HELPER'], *helper_arguments]))\n"
    )
    fake_docker.chmod(0o755)

    result = subprocess.run(
        ["bash", str(SCRIPT), action, "--target", "docker", *extra_arguments],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": f"{executable_dir}{os.pathsep}{os.environ['PATH']}",
            "DATABASE_PATH": str(tmp_path / "stockinfo.db"),
            "PROFILE_TEST_VOLUME_DIR": str(volume),
            "PROFILE_TEST_VOLUME_NAME": volume_name,
            "PROFILE_TEST_VOLUME_HELPER": str(VOLUME_HELPER),
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert yaml.safe_load(config.read_text())["quotes"] == expected_quotes
    assert (volume / asset_name).is_file()
    assert any(
        path.read_bytes() == original for path in volume.glob("sources.yaml.bak.*")
    )
    assert not (tmp_path / "stockinfo.db").exists()


def test_named_volume_anzeige_liest_quellenprofil_ohne_aenderung(tmp_path):
    """Die Volume-Anzeige liest die Datei, ohne eine zweite Quelle zu erfinden."""
    volume = tmp_path / "volume"
    volume.mkdir()
    config = volume / "sources.yaml"
    config.write_text("# stockinfo-profile: yaml\nquotes: [yaml-file]\n")
    result = subprocess.run(
        [sys.executable, str(VOLUME_HELPER), "read", str(volume)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == config.read_text()
    assert sorted(path.name for path in volume.iterdir()) == ["sources.yaml"]


def test_docker_show_nennt_das_benannte_volume(tmp_path):
    """Die Anzeige darf den früheren Unraid-Pfad nicht als aktive Datei ausgeben."""
    executable_dir = tmp_path / "bin"
    executable_dir.mkdir()
    fake_docker = executable_dir / "docker"
    fake_docker.write_text(
        "#!/bin/sh\n"
        'if [ "$1" = volume ]; then exit 0; fi\n'
        'if [ "$1" = run ]; then\n'
        "  printf '# stockinfo-profile: yaml\\nquotes: [yaml-file]\\n'\n"
        "  exit 0\n"
        "fi\n"
        "exit 1\n"
    )
    fake_docker.chmod(0o755)

    result = subprocess.run(
        ["bash", str(SCRIPT), "--show", "--target", "docker"],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": f"{executable_dir}{os.pathsep}{os.environ['PATH']}",
            "PORT": "1",
        },
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "stockinfo-data:/data/sources.yaml" in result.stdout
    assert "quotes" in result.stdout
    assert "/mnt/user/appdata/stockinfo" not in result.stdout


def test_named_volume_custom_asset_collision_erhaelt_config(tmp_path):
    """Eine fremde Fachdatei wird vor Sicherung und Konfigurationswechsel erkannt."""
    input_dir = tmp_path / "input"
    volume = tmp_path / "volume"
    input_dir.mkdir()
    volume.mkdir()
    (input_dir / "sources.yaml").write_text("quotes: [yaml-file]\n")
    (input_dir / "custom.yaml").write_text("new\n")
    (volume / "custom.yaml").write_text("existing\n")
    config = volume / "sources.yaml"
    config.write_text("quotes: [yfinance]\n")

    result = subprocess.run(
        [
            sys.executable,
            str(VOLUME_HELPER),
            "install",
            str(input_dir),
            str(volume),
            "custom.yaml",
            "custom",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "asset_collision" in result.stderr
    assert config.read_text() == "quotes: [yfinance]\n"
    assert (volume / "custom.yaml").read_text() == "existing\n"
    assert not list(volume.glob("sources.yaml.bak.*"))


def test_named_volume_behaelt_bereits_bearbeitete_standard_fachdaten(tmp_path):
    """Ein erneuter Profilwechsel darf die Werte im Volume nicht ersetzen."""
    input_dir = tmp_path / "input"
    volume = tmp_path / "volume"
    input_dir.mkdir()
    volume.mkdir()
    (input_dir / "sources.yaml").write_text("quotes: [yaml-file]\n")
    (input_dir / "assets-standalone.yaml").write_text("# Vorlage\n")
    asset = volume / "assets-standalone.yaml"
    asset.write_text("# Eigene Werte\n")

    result = subprocess.run(
        [
            sys.executable,
            str(VOLUME_HELPER),
            "install",
            str(input_dir),
            str(volume),
            "assets-standalone.yaml",
            "default",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert asset.read_text() == "# Eigene Werte\n"
    assert (volume / "sources.yaml").read_text() == "quotes: [yaml-file]\n"


def test_docker_fehler_meldet_keinen_erfolgreichen_wechsel(tmp_path):
    """Ohne Docker-Zugriff wird kein Profilwechsel als Erfolg ausgegeben."""
    executable_dir = tmp_path / "bin"
    executable_dir.mkdir()
    fake_docker = executable_dir / "docker"
    fake_docker.write_text("#!/bin/sh\necho 'Docker nicht erreichbar' >&2\nexit 44\n")
    fake_docker.chmod(0o755)

    result = subprocess.run(
        ["bash", str(SCRIPT), "--yaml", "--target", "docker"],
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{executable_dir}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "nicht geändert" in result.stderr
    assert "Profil" not in result.stdout
