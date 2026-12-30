# syntax=docker/dockerfile:1
# ─── Stage 1: Dashboard auf der Builder-Architektur bauen ────────────────────
# Das Vite-Ergebnis ist statisch. Auf ARM-Macs vermeidet dies den emulierten
# Node-Build und den separaten amd64-Download; Stage 2 bleibt das Zielsystem.
# Die Node-Version folgt `engines` in dashboard/package.json; ein Test vergleicht beide.
FROM --platform=$BUILDPLATFORM node:26-slim AS dashboard

WORKDIR /dashboard

COPY dashboard/package.json dashboard/package-lock.json ./
# Cache-Mount für den npm-Download-Cache — bleibt über Builds erhalten, auch wenn
# der npm-ci-Layer neu gebaut werden muss (z.B. bei geändertem Lockfile).
RUN --mount=type=cache,target=/root/.npm npm ci

COPY dashboard/ ./

# Leere API-Basis-URL → das Bundle ruft die API relativ auf (same-origin).
ENV VITE_API_BASE_URL=""
RUN npm run build

# ─── Stage 2: Backend + statisches Dashboard ──────────────────────────────────
# Die Python-Version folgt `requires-python` in pyproject.toml; ein Test vergleicht beide.
FROM python:3.14-slim

LABEL org.opencontainers.image.source="https://github.com/MikeMitterer/stockinfo" \
    org.opencontainers.image.licenses="AGPL-3.0-only"

# git für die justetf-scraping-Abhängigkeit (git+https), curl für den Healthcheck.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# Der Plugin-Vertrag wird aus dem Repository installiert (`-e ./plugin_api` in
# den requirements) und muss deshalb **vor** dem pip-Lauf im Image liegen.
COPY plugin_api ./plugin_api
# Cache-Mount für den pip-Download-Cache (kein --no-cache-dir — der Mount ersetzt
# ihn: Wheels bleiben über Builds erhalten statt sie ins Image zu schreiben).
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# pyproject.toml ist die Versions-Quelle — app/__init__.py liest sie zur Laufzeit.
# Die Lizenz begleitet auch das ausgelieferte Image.
COPY pyproject.toml .
COPY LICENSE LICENSING.md THIRD_PARTY_NOTICES.md ./
COPY app ./app

# Alle im Repository mitgelieferten Lizenztexte müssen im fertigen Image liegen.
# Fehlt einer im Build-Kontext, schlägt der Build an dieser Stelle fehl.
RUN test -s /app/LICENSE \
    && test -s /app/LICENSING.md \
    && test -s /app/THIRD_PARTY_NOTICES.md \
    && test -s /app/plugin_api/LICENSE \
    && test -s /app/plugin_api/examples/us-example/LICENSE

# Das Vertragsartefakt liegt neben `app/` — genau dort sucht `app/contract.py`,
# im Repository wie im Image. Ohne diese Zeile antwortet `GET /fields` im
# Container mit 503, während er lokal läuft.
COPY contract ./contract

# Gebautes Dashboard aus Stage 1 — FastAPI serviert es an / (siehe STATIC_DIR).
COPY --from=dashboard /dashboard/dist ./web

# Quellcode genau dieser Version, im Dashboard unter „About“ verlinkt. Fehlt das
# Archiv, bricht der Build hier ab: Ohne Quellcode darf das Image nicht hinaus.
# docker/build.sh erzeugt es; ohne das Skript steht der Befehl in docs/development.md.
COPY stockinfo-source.tgz ./web/

# Swagger UI für /docs, am selben Ort wie im Repository (siehe app/docs.py),
# samt der Lizenztexte, die das Paket mitzugeben verlangt.
COPY --from=dashboard \
    /dashboard/node_modules/swagger-ui-dist/LICENSE \
    /dashboard/node_modules/swagger-ui-dist/NOTICE \
    /dashboard/node_modules/swagger-ui-dist/favicon-32x32.png \
    /dashboard/node_modules/swagger-ui-dist/swagger-ui-bundle.js \
    /dashboard/node_modules/swagger-ui-dist/swagger-ui-bundle.js.LICENSE.txt \
    /dashboard/node_modules/swagger-ui-dist/swagger-ui.css \
    ./dashboard/node_modules/swagger-ui-dist/

# UTF-8 erzwingen (statt C/ASCII) — explizit für Nicht-Python-Prozesse (Shell,
# git, curl) und locale-unabhängige Zahlenformate. Python selbst ist im Container
# ohnehin UTF-8 (PEP 540). Region-Locales wie de_AT.UTF-8 sind im slim-Image NICHT
# generiert und würden auf C zurückfallen — daher C.UTF-8 (immer vorhanden).
# Cache liegt im Volume /data (überlebt Container-Neustarts)
ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    DATABASE_PATH=/data/stockinfo.db \
    STATIC_DIR=/app/web
VOLUME ["/data"]
EXPOSE 8000

# Non-root: Vorgabe für die App ist 'stockinfo' (UID 99 = Unraid 'nobody',
# GID 100 = 'users'); PUID/PGID wählen andere IDs. Der Entrypoint startet als
# root, übergibt /data bei Bedarf an diese IDs, prüft das Schreibrecht und
# gibt die Privilegien dann ab.
RUN useradd --system --uid 99 --gid users --no-create-home stockinfo \
    && mkdir -p /data && chown stockinfo:users /data
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Auf /operational, nicht /ready und nicht /health — drei Fragen, drei
# Antworten:
#
#   /health       Laeuft der Prozess?                    haengt an nichts
#   /operational  Erfuellt er seine derzeitige Aufgabe?  <- der Healthcheck
#   /ready        Ist der Fachbetrieb freigegeben?       503 bei Umzug
#
# Waehrend eines ausstehenden Identitaets-Umzugs weist der Guard jeden
# Fachrequest ab; /ready sagt dann ehrlich 503. Der Prozess ist deswegen aber
# nicht kaputt — er wartet auf die Bestaetigung des Benutzers. Ein
# Healthcheck auf /ready meldete hier unhealthy und behauptete einen Fehler,
# wo eine Rueckfrage laeuft.
#
# **Zurueckgenommen:** Hier stand, der Healthcheck steuere Neustart und
# Traffic-Freigabe. Nachgemessen stimmt das fuer dieses Deployment nicht: Ein
# unhealthy-Container wird von der Docker Engine nicht neu gestartet, die
# Policy --restart unless-stopped reagiert auf einen beendeten Prozess, und
# einen Router, der anhand des Status Traffic freigibt, gibt es im Projekt
# nicht.
#
# Der Pfad steht als HEALTHCHECK_PATH in app/migration_guard.py; ein Test
# vergleicht ihn gegen diese Zeile. Ohne ihn driften die beiden beim
# naechsten Umbenennen unbemerkt bis zum Deployment.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS "http://localhost:${PORT}/operational" || exit 1

ENTRYPOINT ["/entrypoint.sh"]
CMD ["sh", "-c", "uvicorn app.main:app --host \"$HOST\" --port \"$PORT\""]
