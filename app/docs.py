"""Eigene /docs-Route — Swagger-UI mit festem Dark-Styling.

Die FastAPI-Default-Routen (/docs, /redoc) sind deaktiviert; diese Route
liefert das Standard-Swagger-UI-Bundle mit einem eingebetteten Dark-Theme.
Der Invert-Filter-Ansatz ist bewusst gewählt: wenige Zeilen CSS, robust
gegenüber Swagger-UI-Versionswechseln (kein Klassen-für-Klassen-Styling).

**Alle Dateien der Seite kommen aus StockInfo selbst.** Die Vorgabe von
FastAPI lädt sie von einem fremden Server ohne feste Version; ein dort
ausgetauschtes Skript hätte vollen Zugriff auf die API.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse

# Das npm-Paket; seine Version steht nur in `dashboard/package.json`. Das
# Dockerfile legt die Dateien im Image an denselben Ort.
SWAGGER_UI_DIR = Path(__file__).parent.parent / "dashboard" / "node_modules" / "swagger-ui-dist"
SWAGGER_JS = "swagger-ui-bundle.js"
SWAGGER_CSS = "swagger-ui.css"
SWAGGER_FAVICON = "favicon-32x32.png"
SWAGGER_FILES = frozenset({SWAGGER_JS, SWAGGER_CSS, SWAGGER_FAVICON})

_DARK_CSS = """
body { background-color: #0f1115; }
.swagger-ui { filter: invert(88%) hue-rotate(180deg); }
/* Code-Blöcke und Bilder zurückinvertieren — sie sind bereits dunkel/farbecht. */
.swagger-ui .microlight,
.swagger-ui img { filter: invert(100%) hue-rotate(180deg); }
"""


def register_docs(app: FastAPI) -> None:
    """Registriert die dunkle /docs-Route und ihre Dateien an der übergebenen App.

    Args:
        app: Die FastAPI-Instanz (mit ``docs_url=None`` erzeugt).
    """

    @app.get("/docs", include_in_schema=False)
    async def swagger_docs() -> HTMLResponse:
        base = get_swagger_ui_html(
            openapi_url=app.openapi_url or "/openapi.json",
            title=f"{app.title} — Docs",
            swagger_js_url=f"/docs/{SWAGGER_JS}",
            swagger_css_url=f"/docs/{SWAGGER_CSS}",
            swagger_favicon_url=f"/docs/{SWAGGER_FAVICON}",
            # Die Vorgabe von Swagger UI ist ein Prüfdienst im Internet.
            swagger_ui_parameters={"validatorUrl": None},
        )
        html = base.body.decode("utf-8")
        dark = html.replace("</head>", f"<style>{_DARK_CSS}</style></head>")
        if dark == html:
            # Template-Änderung in FastAPI — lieber helle Docs als gar keine.
            return base
        return HTMLResponse(dark)

    @app.get("/docs/{name}", include_in_schema=False)
    async def swagger_file(name: str) -> FileResponse:
        path = SWAGGER_UI_DIR / name
        if name not in SWAGGER_FILES or not path.is_file():
            raise HTTPException(status.HTTP_404_NOT_FOUND)
        # npm-Dateien tragen ein altes Datum; ohne `no-cache` hielte der
        # Browser sie auch nach einem Update jahrelang für frisch.
        return FileResponse(path, headers={"Cache-Control": "no-cache"})
