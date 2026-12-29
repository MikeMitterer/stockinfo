"""Was das Log über einen Fehler verrät, und was nicht."""

import pytest
import structlog

import app.main  # noqa: F401 — stellt die Log-Ausgabe der App ein


def test_ein_traceback_zeigt_keine_lokalen_variablen(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ein Schlüssel in einer lokalen Variable stünde sonst im Log.

    structlog druckt Tracebacks über `rich`, sobald es installiert ist, und
    zeigt dann jede lokale Variable. In der Entwicklungsumgebung bringt
    `pip-audit` das Paket mit.
    """
    pytest.importorskip("rich")

    def fail_with_secret() -> None:
        api_key = "".join(["planted", "-", "key"])
        raise ValueError(f"gescheitert nach {len(api_key)} Zeichen")

    try:
        fail_with_secret()
    except ValueError:
        structlog.get_logger().exception("probe_failed")

    output = capsys.readouterr().out
    assert "gescheitert nach 11 Zeichen" in output
    assert "fail_with_secret" in output
    assert "planted-key" not in output
