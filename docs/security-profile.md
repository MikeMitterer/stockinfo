# Sicherheitsprofil

Was in diesem Projekt schutzwürdig ist und welche Grundsatzentscheidungen
gelten. Ein Konzeptticket, das den Aufbau der App berührt, prüft und ergänzt
es. Bei jedem Code-Ticket prüfen Implementer und Reviewer den Diff dagegen
(Guard `security`, Bericht ist Pflicht).
Leere Abschnitte heißen „noch nicht entschieden“; „keine“ ist eine Entscheidung.

Die Abschnitte beschreiben den Stand des Codes mit Fundstelle. Was als
**Offen** markiert ist, hat Mike noch nicht entschieden; der Ist-Stand ist
dort keine Zusage.

## Sensible Daten

- **Zugangsdaten:** der optionale OpenFIGI-Schlüssel (`openfigi_api_key` in
  `app/config.py`) und jeder Wert, den ein Abschnitt unter `providers` in
  `sources.yaml` einer Quelle mitgibt, etwa der Schlüssel eines Plugins, ob
  im Klartext oder als `${NAME}` aus der Umgebung (siehe
  [Geheimnisse](#geheimnisse)).
- **Persönliche Daten:** keine Benutzerkonten, keine Namen oder Adressen.
- **Geschäftsdaten:** die Liste der beobachteten Wertpapiere (ISINs, Symbole,
  Börsen) samt eigenen Detailwerten. Sie verrät, wofür sich der Betreiber
  interessiert, und gilt deshalb als privat. Kurse, Stammdaten und
  Devisenkurse stammen aus öffentlichen Quellen und sind nicht schutzwürdig.
- **Fremder Code:** Plugins aus `data/plugins/*.py` und aus dem Entry-Point
  `stockinfo.sources` laufen im Prozess der App (`app/plugin_loader.py`).

## Speicherorte

- **Datenbank:** SQLite unter `DATABASE_PATH`, Vorgabe `data/stockinfo.db`;
  im Container das Volume `/data`. Der Entrypoint übergibt `/data` an
  PUID/PGID (Vorgabe 99/100) und startet die App ohne Root-Rechte
  (`docker/entrypoint.sh`, `docker/Dockerfile`).
- **Sicherungen:** in `backups/` neben der Datenbank, höchstens zehn; die elfte
  verdrängt die älteste (`app/services/backup.py`, `app/routers/backups.py`).
- **Quellenkonfiguration:** `sources.yaml` im Daten-Volume, mit Ketten,
  Reihenfolgen und je Quelle einem Abschnitt unter `providers`. Ein Wert dort
  wird im Klartext angenommen: `_resolve` in `app/sources_config.py` ersetzt
  nur einen Wert der Form `${NAME}` und gibt jeden anderen Text unverändert
  weiter. Dass Schlüssel nur als Verweis wie `${OPENFIGI_API_KEY}` dort
  stehen, damit man die Datei weitergeben kann, ist eine Konvention aus dem
  Docstring dieses Moduls, keine Prüfung.
- **Offen:** ob ein Schlüssel im Klartext in `sources.yaml` abgewiesen werden
  soll.
- **Plugin-Pakete:** `data/plugin-env/<hash>/` (`app/plugin_env.py`).
- **Browser:** vier Einträge im `localStorage`, alle über `safeStorage` aus
  ux-foundation: `stockinfo-theme` mit der Themenwahl
  (`dashboard/src/composables/useTheme.ts:3`), `stockinfo-sort` mit Spalte
  und Richtung der Tabellensortierung
  (`dashboard/src/composables/useTableSort.ts:22`),
  `stockinfo-collapsed-groups` mit den eingeklappten Gruppen der Assets
  (`dashboard/src/composables/useCollapsedGroups.ts:4`) und `stockinfo-lang` mit
  der Sprache (`dashboard/src/i18n/index.ts:21`, geschrieben über
  `persistLocale`). Keine Cookies, weder im Dashboard noch vom Backend; kein
  `sessionStorage`, kein IndexedDB, kein Cache-Speicher, kein Service Worker.
  ux-foundation selbst greift nur über `safeStorage` auf den Speicher zu.
- **Repository:** `.env` und `data/` stehen in `.gitignore`.
- **API-Antworten:** Kein Endpunkt gibt einen Schlüssel oder einen
  `providers`-Abschnitt aus. `GET /env` meldet nur, ob der OpenFIGI-Schlüssel
  gesetzt ist (`openfigi_key_set`); `GET /sources` nennt je Quelle Name,
  Rolle, Rang, Datenversion, ob sie arbeiten kann, einen Grund und die
  Kostenart, nicht
  ihren Abschnitt (`source_overview` in `app/services/diagnostics.py`, `SourceEntry` in
  `app/models.py`).
- **Logs:** Kein Log-Aufruf der App übergibt Header, Schlüssel oder den
  Inhalt eines `providers`-Abschnitts direkt. Aus der Konfiguration
  erscheinen `database_path`, `strict_exchange` und aus `sources.yaml` der
  Pfad der Datei, der Profilname, die Namen von Rollen und Abschnitten
  (`load_sources_config` in `app/sources_config.py`) sowie abgewiesene
  Einträge unter `plugins.packages` im Wortlaut (`_packages_from`). Steht in
  einem solchen Eintrag eine URL mit Zugangsdaten, landen sie im Log.
- **OpenFIGI-Schlüssel unterwegs:** Er geht im Header `X-OPENFIGI-APIKEY`
  hinaus, nicht in der URL (`map_isin` in
  `app/providers/openfigi_provider.py`).
- **Tracebacks** enthalten keine lokalen Variablen. `app/main.py` stellt
  structlog dafür auf `plain_traceback` ein. Ohne diese Zeile würde structlog
  sie über `rich` ausgeben, sobald das Paket installiert ist; in der
  Entwicklungsumgebung bringt `pip-audit` es mit.
- **Lücke bei den Logs:** Mehrere Aufrufe übernehmen den Text einer Ausnahme
  wörtlich (`error=str(exc)`, `error_text`), darunter `source_raised` in
  `GuardedSource` (`app/plugin_guard.py`). Schreibt eine Quelle oder ein
  Plugin seinen Schlüssel in eine Ausnahme, steht er im Log.
- **Offen:** ob Logs Schlüssel aktiv herausfiltern sollen, statt sich darauf
  zu verlassen, dass keiner hineingeschrieben wird.

## Geheimnisse

- Der OpenFIGI-Schlüssel kommt über die Umgebungsvariable
  `OPENFIGI_API_KEY` oder `.env`, gelesen von `pydantic-settings`
  (`app/config.py`). Ohne Schlüssel läuft die App mit niedrigerem
  Rate-Limit.
- **Welcher Wert welche Quelle erreicht:** Jede Quelle bekommt nur ihren
  eigenen Abschnitt unter `providers`, nicht die Einstellungen der App und
  nicht die Abschnitte der anderen (`config_for` in
  `app/sources_config.py`). Ein `${NAME}` darin löst gegen alle
  Text-Einstellungen aus `Settings` und gegen die gesamte Prozessumgebung auf;
  ein echter Umgebungseintrag gewinnt (`environment_from` im selben Modul). Die
  eingebaute OpenFIGI-Quelle nimmt ohne eigenen `api_key` den Schlüssel aus den
  Einstellungen (`_openfigi` in `app/sources_registry.py`).
- **Folge:** Eine `sources.yaml`, die jemand übernimmt, etwa aus einem Issue,
  kann über `${NAME}` jede Umgebungsvariable des Prozesses in den Abschnitt
  einer Quelle oder eines Plugins leiten.
- **Offen:** ob `${NAME}` auf eine erlaubte Liste von Namen beschränkt werden
  soll.
- Lesen kann den Schlüssel der Prozess der App und damit auch jedes geladene
  Plugin: Es läuft im selben Prozess und erreicht `os.environ` ohnehin.
- **Quelldiagnose bei `quote_unavailable`.** Den Text einer
  Quellenausnahme schreibt der Anbieter, und er kann eine URL samt Schlüssel
  enthalten. Die REST-Antwort trägt nur Kennung und Eingabe
  (`quote_unavailable_error`, `app/routers/source_errors.py`); den Text
  protokolliert der Server (`quote_unavailable_reason`, `source_raised`).
  `tests/test_error_paths.py` prüft es mit einer Quelle, deren Ausnahme einen
  Schlüssel trägt.
- **Quelldiagnose in `GET /sources` und `GET /analyze`.** Beide nennen eine
  gestörte Quelle nur mit Kennung oder Status; der Text der Ausnahme steht im
  Log. Freien Text einer Quelle geben sie nur dort weiter, wo sie ihn für den
  Leser schreibt: den Satz aus `configuration_problem()` und den Grund einer
  Nichtzuständigkeit (`NotResponsible.reason`). Schreibt ein Plugin dort einen
  Schlüssel hinein, ist er sichtbar.
- Agenten lesen `.env` nicht (Regel `sensible-dateien`).

## Anmeldung

- **Keine.** Es gibt keine Benutzer, Sitzungen oder Tokens. Auch die
  schreibenden Endpunkte sind offen, darunter Instrumente anlegen, ändern und
  löschen, Aktualisieren, Sicherung anlegen, Sicherung einspielen und
  Migration bestätigen (`app/routers/`).
- **Bindung:** `make dev-up` lauscht per Vorgabe auf `127.0.0.1:8000`, also
  nur auf dem eigenen Rechner. Die Adresse kommt aus `HOST` in `.env`, der
  Port aus `--port` der Zeile `backend` in `Procfile.dev`
  (`.env.example`). Der Container lauscht innen auf
  `0.0.0.0:8000` (`ENV` und `CMD` in `docker/Dockerfile`); wer ihn erreicht,
  entscheidet die Port-Freigabe von `docker run`. `host` in `app/config.py`
  bindet nichts, es erscheint nur in `GET /env`.
- **Fremde Webseiten:** `rejection` in `app/access_guard.py` weist jede Anfrage
  ab, die ein Browser für eine andere Webseite schickt. Ausgenommen sind die
  Ursprünge aus `CORS_ORIGINS` (Vorgabe nur `http://localhost:5173`) und das
  Öffnen von Dashboard und `/docs`. Beide lassen sich nicht in einen fremden
  Rahmen einbetten (`FRAME_POLICY`).
- **Hostnamen:** Dieselbe Funktion weist unbekannte Hostnamen ab (Schutz vor
  DNS-Rebinding). Erlaubt sind IP-Adressen, private Namen und `ALLOWED_HOSTS`.
- **Restlücke:** Über `http://` an eine Adresse außer `localhost` schickt der
  Browser kein `Sec-Fetch-Site`. Unterdrückt die fremde Seite auch den
  `Referer`, ist ihr `GET` nicht von `curl` zu unterscheiden. `GET /quote` kann
  so ein Instrument anlegen; lesen kann die Seite die Antwort nicht.
- **Offen:** Die App setzt heute ein vertrauenswürdiges Heimnetz mit einem
  Betreiber voraus. Ob das die Grundsatzentscheidung ist oder eine Anmeldung
  kommen soll, ist nicht entschieden.

## Zugriffe von außen

- **HTTP-API:** ISINs, Symbole, Listing-IDs, Detailwerte und
  Sicherungsnamen. Pydantic-Modelle prüfen die Form. Ein Sicherungsname ist
  ein Name, kein Pfad: `_NAME_PATTERN` in `app/services/backup.py` weist
  Schrägstriche, `..` und absolute Pfade ab.
- **Datenquellen:** Antworten von Yahoo (yfinance), OpenFIGI, der
  Bundesbank und weiteren Quellen gelten als unzuverlässig, nicht als feindlich. Sie bilden keine
  Pfade oder Befehle.
- **Plugins:** Wer ein Plugin einträgt, vertraut ihm; es läuft mit den
  Rechten der App. `app/plugin_guard.py` fängt Fehler ab und öffnet nach
  drei Fehlschlägen in Folge einen Schutzschalter. Einen hängenden Aufruf
  bricht er nicht ab; das ist eine dokumentierte Grenze.
- **`sources.yaml`:** vom Betreiber geschrieben oder von ihm übernommen; die
  App vertraut dem Inhalt. `${NAME}` ist die einzige Ersetzung, keine
  Vorlagensprache, darf aber jede Umgebungsvariable nennen (siehe
  [Geheimnisse](#geheimnisse)). Paketnamen unter `plugins.packages` müssen die
  Form `name==version` haben (`_packages_from` in `app/sources_config.py`),
  sonst werden sie abgewiesen.
- **`GET /quote` legt an:** Ein unbekanntes Instrument, das eine Quelle
  auflösen kann, wird dabei gespeichert.
- **Seite `/docs`:** Skript, Stil und Symbol liefert StockInfo selbst aus
  (`app/docs.py`); die Seite lädt nichts von fremden Servern. Die Version von
  Swagger UI steht fest in `dashboard/package.json`.

## Ausführung

- **`pip install`** für die in `sources.yaml` genannten Plugin-Pakete
  (`_pip_install` in `app/plugin_env.py`): als Argumentliste ohne Shell,
  Pakete vorher auf `name==version` geprüft (`_PIN` in
  `app/sources_config.py`), nur Wheels (`--only-binary=:all:`), Constraint
  auf die installierte `stockinfo-plugin-api`, mit Zeitgrenze und
  `check=True`.
- **Plugin-Import** beim Start; ein fehlerhaftes Modul wird gemeldet und
  übersprungen (`app/plugin_loader.py`).
- **Entrypoint:** startet als root, prüft PUID/PGID und gibt die Rechte per
  `setpriv` ab, bevor die App startet (`docker/entrypoint.sh`).
- Weitere fremde Befehle startet die App nicht.
- **Entwicklung, `make setup`:** löscht die `.venv` des Checkouts mit
  `rm -rf` und legt sie neu an, wenn ihr Python nicht in der Mindestversion
  startet oder `.venv` ein Link ist. Der Ordner steht fest (`override VENV`
  im Makefile, ein Make-Argument `VENV=…` lenkt ihn nicht um); bei einem Link entfernt
  `rm -rf` nur den Link, das Ziel bleibt unberührt. Der Interpreter kommt aus
  `python3` im `PATH` oder aus `PYTHON_BOOTSTRAP`, von Make gequotet.
- **Entwicklung und Image-Build, `npm ci`:** führt Installationsskripte der
  Pakete aus. Das von `@scarf/scarf` (kommt mit Swagger UI) verschickt sonst
  Nutzungsdaten; `scarfSettings` in `dashboard/package.json` schaltet es ab.
