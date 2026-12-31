# Changelog

Generated from release tags and Conventional Commits.

## v1.12.0+261231.1024.6368b — 2026-12-31

StockInfo is now licensed under AGPL 3.0, the plugin API under Apache 2.0; indices such as MSCI World and a help page to build their symbols; country and sector weights of ETFs; assets grouped by type with price history and details below each asset; past exchange rates via GET /fx/history; requests from foreign websites and unknown hostnames are rejected

### Features

- Indizes wie MSCI World und MSCI ACWI aufnehmen (T-173) (`38a4e16`)
- Länder- und Sektorgewichtung von ETFs (T-98) (`6002a1c`)
- Hilfeseite für Indizes mit Kürzel-Baukasten (T-175) (`dbfc85a`)
- Hilfeseite zeigt zuerst Indizes mit langer Kursreihe (T-178) (`d7ad3fe`)
- Einstellungen ohne Seitenüberschrift (T-179) (`cc6dbec`)
- Assets nach Typ gruppiert, Gruppen einklappbar (T-180) (`2b780e8`)
- frühere Wechselkurse über GET /fx/history (T-181) (`9d11e36`)
- Kursverlauf und Zusatzinfos als Reiter unter dem Asset (T-182) (`3713598`)
- Kursverlauf mit gerader Linie und markiertem letztem Kurs (T-183) (`3c6651c`)
- StockInfo steht unter der AGPL 3.0 (T-197) (`ff28309`)
- Plugin-API steht unter der Apache License 2.0 (T-198) (`09eb97a`)

### Fixes

- Datenbankvergleich nimmt die Dateiquelle aus dem eigenen Archiv (T-173) (`b52353a`)
- Leerzustand der Gewichtung nennt den Weg zur Abfrage (T-98) (`b822d0e`)
- Von Hand eingegebene MSCI-Nummer wird erkannt (T-175) (`db422ab`)
- SMI aufnehmen und Symbolwege ohne Serverfehler ablehnen (T-176) (`f4ba7c7`)
- Kursverlauf bleibt bei mittlerer Fensterbreite im Bild (T-182) (`c9accdb`)
- Tracebacks ohne lokale Variablen, Dev-Server gibt nur das Dashboard heraus (T-185) (`0cadf7e`)
- abgelehnte Assets hinterlassen keine Zusatzinfos (T-186) (`5a5ec48`)
- Grenzen eigener Werte und nicht geführte Gattung auf jedem Weg gleich (T-187) (`8ce8bab`)
- fehlende Fehlermeldungen und falsch gezeigte Werte (T-188) (`1668436`)
- Grund eines gescheiterten Betriebsstarts nennen (T-188) (`8dacf5e`)
- Abbrüche des Quellenprofils nennen Grund und nächsten Befehl (T-191) (`72264a5`)
- Fremde Webseiten und unbekannte Hostnamen abweisen (T-193) (`9fd87e9`)
- Fehlertexte von Quellen bleiben im Log (T-194) (`000992b`)
- API-Dokumentation lädt nichts mehr von fremden Servern (T-195) (`59b662c`)
- Ausfall einer Fondsdatenquelle bricht die Kursabfrage nicht ab (T-196) (`cadf8e1`)

### Other changes

- Doppelte Regeln zusammengeführt (T-189) (`4309af0`)
- Datenumzug aus db.py lösen, ungenutzte Pflichtangaben entfernen (T-192) (`c16d645`)

### Documentation

- Swagger-Bild und Unraid-Anleitung nach Prüfung quittiert (T-173) (`022dfb6`)
- Vorrang eigener Gewichtungen in den READMEs (T-98) (`2c13183`)
- Bilder und READMEs nach Prüfung quittiert (T-98) (`ec3b8e1`)
- Bilder und Anleitungen nach Prüfung quittiert (T-175) (`f210be3`)
- Dashboardbilder nach Prüfung quittiert (T-175) (`75f1dd1`)
- Swagger-Bild nach Prüfung quittiert (T-176) (`e28321b`)
- Dashboardbilder und docker/README nach Prüfung quittiert (T-178) (`e55192d`)
- Dashboardbilder nach Prüfung quittiert (T-179) (`0102c27`)
- drei Hinweise der Doku-Prüfung quittiert (T-182) (`d43c043`)
- Screenshots nach der Breitenkorrektur quittiert (T-182) (`b061855`)
- Bild des Detailbereichs quittiert, zeigt keinen Kursverlauf (T-183) (`bcff5bf`)
- Bild der API-Doku und Unraid-Anleitung quittiert, beide ohne betroffene Aussage (T-184) (`bc741dc`)
- Bilder und README gegen T-188 geprüft, nichts zu ändern (`2365b6f`)
- Hinweise zu Screenshots und README geprüft (T-193) (`98f6100`)
- Hinweise der Doku-Prüfung nach T-194 quittiert (`5b0e621`)
- Quittungen auf den zusammengeführten Stand gebracht (T-194) (`9c9c592`)
- Plugins dürfen unter jeder Lizenz stehen (T-197) (`6b840b3`)
- Regel für Beiträge wie in StockPortfolio (T-197) (`e376db6`)
- Sicherheitsprofil berichtigt, alte Arbeitspapiere verschoben (T-200) (`177ab2e`)

## v1.11.0+261226.1828.fed273 — 2026-12-26

Node 26 as minimum version and in the Docker image; audit fixes for the dev tooling

### Other changes

- Node 26 als Mindestversion und im Docker-Image (T-171) (`0f85bba`)
- Schwachstellen der Entwicklungswerkzeuge beheben (T-172) (`dc5bf27`)

## v1.10.0+261226.1612.1508e — 2026-12-26

Readable instrument names from the quote source; hints open on tap and stay on screen on phones; settings tabs and hints work with the keyboard; a backend outage is reported once; dashboard built on shared ux-foundation 0.14.1 components

### Features

- ✕ der Meldungen in der Sprache der App benennen (T-166) (`90a656b`)

### Fixes

- Kurse im Diagramm mit genug Nachkommastellen zeigen (T-161) (`9d19392`)
- Ausfallmeldung nach gescheiterter Änderung erneut zeigen (T-164) (`ec24089`)
- lesbaren Namen der Kursquelle vor dem aus OpenFIGI verwenden (T-167) (`9c703e7`)
- Farbschema-Auswahl für Hilfstechnik benennen (T-168) (`4e114b2`)
- langer Datenbankpfad verbreitert die Umgebungsseite am Handy nicht mehr (T-169) (`72dc0c3`)

### Other changes

- Einstellungsrahmen, Theme, Statuszeile und Fortschrittsleiste aus ux-foundation 0.11 (T-160) (`ace15b9`)
- Kursverlauf über UxLineChart und UxRangeSelector aus ux-foundation (T-161) (`b5b242b`)
- Aktualisieren-Knopf über UxRefreshButton aus ux-foundation (T-162) (`194972a`)
- Rückfragen vor Löschen und Börsenwechsel über UxConfirmDialog (T-163) (`2273b25`)
- Backend-Abfrage über useBackendHealth, Ausfall einmal melden (T-164) (`fc06c50`)
- Sprachwahl über UxLanguagePicker aus ux-foundation (T-165) (`03cadf0`)
- Über-Reiter über UxAboutPanel aus ux-foundation (T-165) (`2c13199`)
- Rückfrage vor dem Wiederherstellen über UxConfirmDialog (T-163) (`91a8d29`)
- ux-foundation auf 0.13.0 heben (T-168) (`c14c4ed`)
- ux-foundation auf 0.14.0 heben (T-169) (`39ad70e`)
- ux-foundation auf 0.14.1 heben (T-170) (`bd1a7f6`)

### Documentation

- Dashboard und Detailbereich auf Stand 1.9.0 (T-166) (`433835f`)
- Bilder nach Umstellung der Rückfragen quittiert (T-163) (`d273fcf`)
- Dashboard und Detailbereich mit lesbaren Namen (T-167) (`bbd8b58`)
- Unraid-Bilder nach T-169 quittiert, sie zeigen die geänderte Seite nicht (T-169) (`9cd33f4`)

## v1.9.0+261129.1632.f33dd — 2026-11-29

Documented test instance for consumers: local file data and network-free start; dashboard tests on Vitest 5, vue-tsc 3 and audit fixes for the dev tooling

### Other changes

- Vitest 5.1.2 statt 2.1.9 (T-72) (`7e5d5fe`)
- Audit-Befunde der Entwicklungswerkzeuge behoben, vue-tsc 3 (T-159) (`234357d`)

### Documentation

- Testinstanz für Konsumenten als zugesagter Startweg (T-99) (`24502eb`)
- Paketliste heißt plugins.packages (T-99) (`e5b8006`)

## v1.8.0+261128.1710.f304e — 2026-11-28

make output via CLITheme with the version in the help header (make version and tags removed); make setup rebuilds a dead .venv with python3 from PATH

### Fixes

- tote .venv mit python3 aus dem PATH neu bauen statt mit python3.14 (T-156) (`10993cc`)

### Other changes

- Ausgabe über die Bash-Libs von CLITheme, version und tags entfallen (T-157, T-158) (`0a4b770`)

## v1.7.2+261125.1331.0df41 — 2026-11-25

make setup repairs itself: broken .venv interpreter links, changed plugin package dependencies and missing BashLib are set up automatically

### Fixes

- .venv mit totem Interpreter-Link neu anlegen, Prüf-Targets richten selbst ein (T-153) (`59dd08e`)
- BashLib zur Laufzeit samt BASH\_LIBS exportieren, make.lib.sh lädt darüber (T-153) (`fe3ddf7`)
- precheck nennt den nächsten Schritt auch bei BASH\_LIBS von außen (T-153) (`b944dbb`)
- .venv ohne lauffähiges Python gilt trotz Stempel als nicht eingerichtet (T-153 R1) (`4cf89f6`)
- .venv folgt Abhängigkeiten und Entry-Points des Plugin-Pakets (T-154) (`2cce59f`)

### Other changes

- BASH\_LIBS mit = und require-bash-libs statt BASHLIB\_ENV in jeder Rezeptzeile (T-155) (`ff19ef5`)

### Documentation

- quality und audit brauchen BashLib und richten sie selbst ein (T-155) (`2503ae3`)

## v1.7.1+261123.1146.c5855 — 2026-11-23

Python 3.14 for the development environment, linting and the container image

### Fixes

- Hinweis beim Ersetzen der .venv mit ⚠ wie im Qualitätsprofil (T-152) (`e4268c0`)
- Interpreter für die .venv liest die Shell, Doku zum Ersetzen (T-152 R1) (`b0b7bdc`)

### Other changes

- Python 3.14 für .venv, requires-python, ruff und Image (T-152) (`c049a5f`)

## v1.7.0+261122.1139.2f40c — 2026-11-22

Error and diagnostic codes instead of German sentences, background refresh in minutes, quality gates in make check, dev stack ports via dev-ports

### Features

- make push verlangt den Release-Tag in origin (`1bfba83`)
- hints liest Repo-Adresse und Release-Tag über repo-info (T-133) (`844766a`)
- Intervall in Minuten und erster Refresh beim Start (T-136) (`7be1852`)
- Ablehnungen als Kennung mit Werten statt deutscher Sätze (T-139) (`cb1cc12`)
- abgelehnte Detailwerte nennen Grund und Beschriftung (T-139) (`86061ca`)
- Erfolgs- und Diagnosefelder als Kennung statt Satz (T-148) (`743090c`)
- Ports des Dev-Stacks über dev-ports --port-of (T-150) (`07c18a2`)
- Ports nach dem dev-ports-Modell, .dev-ports.conf.sh entfällt (T-132) (`331805f`)

### Fixes

- DevTools-Quelle im Makefile aus DEVTOOLS\_SOURCE lesen (T-123) (`77a4216`)
- Ordner der Sicherungen im Sicherheitsprofil nennen (T-124) (`f268a87`)
- englischer Modulname im Importtest von plugin\_env (T-127) (`b2dced4`)
- Dev-Ports nur aus .dev-ports.conf.sh (`cab16d7`)
- sources-profile.sh fragt lokal den Dev-Port ab (`753815e`)
- tag-\* committen den Changelog lokal, nichts wird gepusht (`e17d439`)
- Release-Tag wie gitDockerTag nur aus v-Tags wählen (`6970687`)
- hints ohne devtools command (T-135) (`5193cb2`)
- vue 3.5.45 und vue-i18n 11.4.23 gegen bekannte Lücken (T-137) (`81ed647`)
- ExchangesPanel-Test prüft den Rollennamen über analysis.role (T-137) (`45dba85`)
- feste Texte, Gattungen, Einheiten und Sprachweiche über den Katalog (T-138) (`97cb63c`)
- Typen von name, type und Kurswährung wie im Backend (T-141) (`b7cc10a`)
- Zahl der aufbewahrten Sicherungen aus der API statt fest im Dashboard (T-141) (`2d39543`)
- Bash-Variablen groß, Abbrüche mit ✗ und nächstem Befehl (T-143) (`4aa3c50`)
- justetf-scraping wieder aus upstream druzsan/justetf-scraping (T-145) (`3204502`)
- dev-down über dev-ports, dev-up nennt den Weg nach einem Absturz (T-132) (`12e0389`)
- Quellen-Ausnahmetext nur ins Protokoll, Vertrag 5.0.0 (T-139 R1) (`7d0305e`)
- backup\_incompatible behauptet keine andere Quellenlage (T-148 R1) (`082b77f`)
- dev-up und dev-down wie in den Nachbarprojekten (T-132) (`863d305`)
- dev-up nennt den Installationsbefehl, Doku grenzt den Socket-Fall ein (T-132 R1) (`ec4a898`)
- BashLib vor dev-up, dev-down, up und down prüfen (T-149 R1) (`54c1ebc`)
- precheck verlangt auch make.lib.sh (T-149 R2) (`2263a24`)
- hints ohne ProjectTools, Werkzeuge aus .tools/ auch unter Make 3.81 (T-150 R1) (`e196a27`)
- Werte von außen in hints über die Umgebung, Ports nicht überschreibbar (T-150 R2) (`5ab61b0`)
- Backend-Port nur einmal, Procfile und Proxy fragen dev-ports (T-132 R2) (`cc2546e`)
- Dashboard-Einzelstart aus dem Projekt-Root, unvollständiges Proxy-Ziel stoppt Vite (T-132 R3) (`92affca`)
- clean nur feste Pfade, build-check prüft die Image-ID und räumt immer auf (T-151 R1) (`0bf0fe3`)

### Other changes

- Werkzeuge über pipx statt .libs-Symlinks einrichten (`8cf286c`)
- Makefile an makefile-conventions angleichen (`809b86a`)
- englische Bezeichner im Produktivcode, Gate-Fehler aus dem Katalog (`f3fe2bb`)
- help, info und hints über make.lib.sh im CLI-Theme (T-134) (`d918d46`)
- Qualitätslauf – Profil, Doppelungen und tote Stellen (T-137) (`c5c2cab`)
- Kennzahlenfelder und ihre Art nur in CANONICAL (T-140) (`f8cb8b9`)
- Schlüsselfelder je Identitätsform in IDENTITY\_KEYS (T-140) (`1a4d27d`)
- Rollen der Quellenkette aus dem Plugin-Vertrag (T-140) (`b27f0d1`)
- Fehlertext Typ: Meldung einmal in app/error\_text (T-140) (`adaf078`)
- MIC-Name, Paar-Symbol und Kern-MICs je einmal (T-140) (`40a022a`)
- eine Übersetzung EtfDetails → Reading, declared() aus dem Vertrag (T-140) (`ca80022`)
- Diagnose und Identitätsformen einer Quelle je einmal (T-140) (`3dcf463`)
- Listing als Resolved einmal in app/plugins/resolution (T-140) (`5a00869`)
- Regionen, Abdeckungsarten und Vorgaben des Vertrags je einmal (T-140) (`0eb52b8`)
- Rolle mit Detail-Schema benannt statt dreimal "etf\_meta" (T-140) (`40ae9e6`)
- Lade- und Fehlergerüst in useRequest, API-Pfade nur aus paths.ts (T-141) (`3d315b9`)
- Schutz gegen veraltete Antworten in useRequest, Grund beim Speichern (T-141) (`1523566`)
- Sortierspalten, Pence und yaml-file je einmal (T-141) (`fd3d7fc`)
- Dialoginhalt und Fokus auf Abbrechen je einmal (T-141) (`3022c82`)
- Aktionsleiste einmal in InstrumentActions (T-141) (`d35afd9`)
- Abbildung der Quellenfehler in routers/source\_errors (T-142) (`f5d6819`)
- Diagnose, Migration und Feldkatalog in Dienste, Betriebszustand an einer Stelle (T-142) (`c5643f7`)
- messbare Grenzen in make check, make audit als Bericht (T-144) (`72c8a7f`)
- Kennzahlen nur noch über OpenDetails bearbeiten (T-141) (`f71a68c`)
- alle Fehlerantworten der Router über ApiError (T-139) (`d50e568`)
- Makefile nach makefile-conventions, Werkzeuge aus .tools/ (T-149) (`43f6dde`)
- Releases über tag-version, clean und build-check, dockerhub-readme als Befehl (T-151) (`2ee6ed6`)

### Documentation

- Board-Dateien vor der Umstellung auf agent-lessons nicht mehr voraussetzen (`0a1a845`)
- Sicherheitsprofil aus der agent-lessons-Vorlage anlegen (`9f92066`)
- Ist-Stand im Sicherheitsprofil per Inventar belegen (`fde11ad`)
- Aussagen korrigieren, die nicht mehr stimmen; dev-up nur lokal (`42261dc`)
- englisches Beispiel im Docstring des Plugin-Laders (`cba9fe5`)
- Absatz zu den Dev-Ports neu umbrochen (`567df9f`)
- development.md nach hints-Änderung geprüft (T-135) (`84643f3`)
- Screenshots nach T-136 geprüft (`d402c0a`)
- Feld Refresh interval (minutes) aus dem Template (T-136, R1-F1) (`2790c5b`)
- Hinweise nach dem Qualitätslauf geprüft (T-137) (`6e01826`)
- READMEs und Screenshots nach T-138 geprüft (`923ddd7`)
- erlaubte Regionen einer ExchangeSpec nennen (T-140) (`eb5914d`)
- Swagger-Screenshot nach T-140 geprüft (`ee5e70f`)
- Swagger-Screenshot nach T-142 geprüft (`5be4091`)
- Screenshots und READMEs nach T-141 geprüft (`404c1c4`)
- Screenshots und READMEs nach T-139 geprüft (`db1fe10`)
- Screenshots nach der Beschriftung in Fehlermeldungen geprüft (T-139) (`91bdd95`)
- Swagger-Screenshot nach der ApiError-Umstellung geprüft (T-139) (`6f849b3`)
- Screenshots und READMEs nach T-139 Runde 1 geprüft (`5eedd17`)
- Screenshots und READMEs nach T-148 geprüft (`434df79`)
- READMEs nach T-148 Runde 1 geprüft (`8a152b3`)
- welche Targets BashLib brauchen und vor jeder Aktion abbrechen (T-149 R1) (`2c8a9e7`)
- Settings-Felder erkennt die Prüfung seit ProjectTools v0.12.0 (T-150) (`dd78fec`)

## v1.6.0+261015.2039.a7b4e — 2026-10-15

1.6.0: justETF fund metrics fixed, third-party notices, reworked documentation, REST contract without unbuilt promises

### Features

- docs-check mit Config, Make-Target und Pre-Commit-Hook einrichten (`bc8e0c8`)
- Hinweise zu Fremdkomponenten in THIRD\_PARTY\_NOTICES.md (`a3faa7f`)

### Fixes

- dev-down beendet nur overmind dieses Projekts (`c14ee87`)
- Pre-Commit-Hook prüft den vorgemerkten Stand, Pflichtdateien mit Grund (`e57c7f4`)
- Hook löst relativen PROJECT\_TOOLS-Pfad auf, Deno 2 als Voraussetzung (`9fc2e8e`)
- justetf-scraping auf Fork mit Korrektur der Basistabelle pinnen (`86d0e15`)
- justETF-Antwort ohne Kennzahlen lässt den gespeicherten Stand stehen (`558add9`)
- Anzahl der geprüften Lizenzdokumente aus der Liste nennen (`1d3ad0b`)
- Inter-Copyright vollständig aus der Paketlizenz (`c68c088`)
- README-Vorlage und Unraid-Absatz korrigieren (`8e80372`)

### Other changes

- JSON-Vertragstest, Fixtures und planned entfernen (T-110) (`5b3a929`)

### Documentation

- Dashboard, Detailbereich und Swagger auf Stand 1.5.0 (`f1048b5`)
- Detailbereich-Screenshot in README und Docker-Anleitung (`dbbcc1f`)
- Hinweis auf StockPortfolio (`4944adf`)
- StockPortfolio als eigener Abschnitt (`fa33e90`)
- StockPortfolio-Abschnitt vor die Release-Highlights (`dc050ba`)
- doppelte Leerzeile entfernt (`6a144c1`)
- Verbrauchererklärung auf EUPL-Ausschlüsse mit Vorbehalt umstellen (`be6f400`)
- deutsche Fassung README.de.md und Kopf nach der Vorlage (`2b0953d`)
- README nach dem Skill, Entwicklung in docs/development.md (`e5e237c`)
- EUPL-Baustein des Skills, Vertragsdoku ohne geplanten Ablauf (`6e004ea`)
- Lizenz-Kurzform in docker/README.md, Fixtures nicht als Laufzeitvertrag (`86588e9`)
- Sprachfassungs-Regel beim Pre-Commit-Hook erklären (`4d41532`)
- About-Punkt und Werkzeugerklärungen kürzen, Skill docs-conventions (`35d9761`)
- Swagger-Screenshot nach Docstring-Änderung quittiert (`da653ce`)
- Übersicht, Rücksprünge und Befehlsblöcke nach docs-conventions (T-111) (`dcd735d`)

## v1.5.0+261003.1224.04ac2 — 2026-10-03

chore: bump version to 1.5.0

### Features

- berechnete Volatilitaet fuer alle Gattungen deklarieren (`fecdad0`)
- berechnete Werte mit Quellname und Stand anzeigen (`9b55a13`)
- SQLModel-Session und Modelle der Kerntabellen (`c08d328`)
- Vorher-nachher-Vergleich auf einer Kopie des Arbeitsbestands (`7e0be2c`)
- Sicherungsliste und Quellen mit vergleichen, Laufpfade ausblenden (`780abf3`)

### Fixes

- Fondsgroesse durchgehend in Mio. EUR (`20b673a`)
- Fondsgroesse in der Eingabewaehrung anzeigen, Bezeichner englisch (`12fac6c`)
- Typvertrag von SourceSpec.build auf Settings abstimmen (`8e6438c`)
- Datenbankpfad strukturiert an die Engine geben (`732eebe`)
- Nur-Lese-Zugriff oeffnet Sicherungen auch in Sonderverzeichnissen (`b84351e`)
- T-93 Runde 1 nacharbeiten (B1–B4), Node 24 als Mindestversion (`ee5d856`)
- Zeitpunkt der Quelle als quote\_time weiterreichen (T-94) (`8991a55`)
- vertippte ISIN als ISIN-Fehler melden (T-95) (`f200fa3`)
- T-93 Runde 3 — W4 prüft wörtlich, Start auf dem Hauptmonitor (`fa2a29f`)
- Runde-1-Befunde — Exit-Code, Aufräumen, keine Ausnahmen, Persistenz, sichtbares W17 (`c72cdaf`)
- Schreibweg prüft HTTP-Status und eine echte Aktualisierung (B6) (`46f908d`)

### Other changes

- Datenbankmodule nach app/persistence verschieben (`2b5f908`)
- SQL aus Migrationsrouter und Sicherungsdienst loesen (`7018e45`)
- Dienste haengen am Interface QuoteStore (`6c9d399`)
- SQL-Fragmente, Berichtsfelder und Vertragstypen nachziehen (`88d54d8`)
- Datenbankdatei nur noch im Persistenzordner anfassen (`44f72ab`)
- Repository und Detailspeicher auf SQLModel (`2b1b50d`)
- Modellspalten typgerecht mit col() ansprechen (`6366844`)
- uebrige Tabellen auf SQLModel, rohes SQL nur noch begruendet (`81d9434`)
- Tabellenname des Umzugsberichts typgerecht (`833e3cf`)

### Documentation

- Dashboard und Swagger auf Stand 1.4.0 (`1407d05`)
- Fondsgroessen-Waehrung ueberall zutreffend beschreiben (`2caca38`)
- Projektaufbau nennt app/persistence (`1d02a82`)
- Projektaufbau nennt SQLModel (`880884c`)
- Grammatik im Session-Docstring (`7d0be5e`)
- T-95 Grenze der ISIN-Ablehnung genau benennen (`c0dd47e`)
- /fx und /backups in der Endpunkt-Tabelle (`20d6080`)
- Hinweis auf inoffizielle Quellen justETF und Yahoo (`23c0547`)
- Support-Erwartung in allen drei Anleitungen (`1376375`)
- CORS\_ORIGINS für StockPortfolio erklären, PUID/PGID nicht bewerben (`846868a`)
- justETF und Yahoo als Voreinstellung benennen (`f720529`)
- Release-Highlight 1.5.0, CORS-Hinweise für StockPortfolio entfernt (`ad10866`)

## v1.4.0+261001.2241.6c366 — 2026-10-01

Datenhinweis im Dashboard, robusterer Containerstart bei Rechteproblemen, make setup und Hinweise zum Betrieb nur im Heimnetz oder per VPN

### Features

- Datenhinweis unter der Assets-Übersicht (`4acdc02`)

### Fixes

- Datenhinweis unter statt in der Assets-Karte (`acf9dd9`)
- Containerstart bei Rechteproblemen absichern (`8d91b4d`)
- ID-Pruefung und Abhilfe-Meldungen schaerfen (`8b1cd51`)
- chmod-Abhilfe bei passendem Eigentuemer ohne Schreibrecht (`d495030`)

### Other changes

- make setup richtet .libs, .venv und Dashboard ein (`fa5b240`)

### Documentation

- Internetfreigabe warnen, Routenliste berichtigen (`3733624`)
- Loopback nativ und in Docker getrennt erklaeren (`8b89864`)
- Login-Proxy schliesst StockPortfolio aus, nur LAN und VPN nennen (`b93ff36`)
- StockInfo nur im Heimnetz oder per VPN betreiben (`7b46d6b`)

## v1.3.0+260928.1407.95b90 — 2026-09-28

About-Seite mit Datenhinweisen und Anbieterangaben

### Features

- add data use notice and About links (`6134b6b`)
- complete StockInfo About provider panel (`5d0ea26`)
- Changelog aus Tags erzeugen und veröffentlichen (`66ca7b1`)

### Fixes

- Backup in den Einstellungen einheitlich benennen (`67f72c0`)
- consolidate About provider details (`eece7d4`)
- Fehlermeldung bei leerer Serverantwort anzeigen (`cb7fbe7`)
- YAML-Tagesreihen ohne Datumsfenster prüfen (`78059a8`)

## v1.2.0+260927.2159.9e591 — 2026-09-27

StockInfo unter EUPL 1.2 bereitstellen

### Features

- sync readme after successful image push (`6f31bbc`)

### Fixes

- call isolated Bash uploader from push (`0cef0f0`)

### Documentation

- README und API-Referenzen auf aktuellen Stand bringen (`d2f0827`)
- document defaults and complete review evidence (`a7e37ba`)
- add dedicated Docker Hub installation guide (`efeab04`)
- Installation und Betrieb in eigene Anleitung auslagern (`68702c6`)
- Installationskurzfassung gemäß Skill ergänzen (`f6abd45`)
- Doppelte Installationsangaben durch Verweise ersetzen (`b975952`)
- Apps als Standardinstallation beschreiben (`a26fbbf`)

## v1.1.0+260926.1131.84631 — 2026-09-26

Instrument-Types können abgefragt werden

### Features

- Verfügbare Plugin-Assettypen über REST bereitstellen (`a559c09`)

### Fixes

- Feldbeschreibungen durchgehend auf Englisch liefern (`fc0063e`)
- Plugin-Typkatalog auch aus Swagger weiterleiten (`fc67ea3`)

## v1.0.0+260925.1818.661d5 — 2026-09-25

StockInfo 1.0.0: AGPL-Lizenz und geprüfte Docker-Veröffentlichung

### Breaking changes

- Identitaet als getaggte Union, API\_VERSION 2 (`c767ca1`)
- QuoteResponse verbietet unbekannte Felder (`29bed9f`)
- core\_version auf 3.0.0 — und warum hier statt in T-38 (`15f94f4`)
- Identitaets-Union bis in die Oberflaeche (`e792447`)
- der Frischstart zerstoert die Formregel nicht mehr (`fadd6f6`)

### Features

- ETF-Metadaten je nach Domizil aus justETF oder Yahoo (`809c48a`)
- Vertragspaket für Datenquellen-Plugins skizziert (`840121c`)
- REST-Core als pruefbares Artefakt festgeschrieben (T-24, Teil 1) (`403020b`)
- Vertrag zur Laufzeit abfragbar, Waehrung ist Pflicht (T-24, Teil 2) (`d792ce9`)
- Aufloesung erreicht mehr Maerkte (T-18) (`32e08ea`)
- Quellen antworten differenziert statt mit None (T-20) (`5d79a6d`)
- (ticker, mic) und listing\_id neben symbol (T-21, Teil 1) (`fce1bab`)
- neue Papiere bringen ticker und mic mit (T-21, Teil 2) (`6abce88`)
- Boersenkatalog trennt Handelsplaetze von Sammelcodes (`0f79eec`)
- Ablehnungsgruende und Vorschau-Bausteine fuer T-21 2A (`18040d4`)
- Umzug ausfuehren, Bericht ueberlebt die geloeschte Zeile (`595e134`)
- Pending-Guard mit abgeleiteter Allowlist (`0a33c50`)
- /quote?symbol= lehnt ein unzuordenbares Symbol ab (`6d9ebaa`)
- Pflichtablauf verdrahtet — Guard, Endpunkte, /operational (`f702bee`)
- die Pflicht-Oberflaeche fuer den Identitaets-Umzug (`5b0fa31`)
- created als Tatsache der schreibenden Transaktion (`38940ec`)
- Zwei-Formen-Eingaberegel und Intake-Service (`20daa7a`)
- core\_version 2.0.0 mit Aufnahmeweg und zugesagter Identitaet (`62130cb`)
- mehrdeutiges Symbol ist ein 409 mit Kandidaten statt geratenem Listing (`2dd0dc3`)
- Quellen aus sources.yaml statt aus der Verdrahtung (T-22) (`20af8fa`)
- Contract-Kit fuer alle fuenf Rollen (T-27a) (`6121a94`)
- OpenFIGI als Resolver-Rolle, mit Integrationstest (`ebf8a14`)
- Registry laedt Quellen ueber zwei Wege (`e2578c6`)
- justETF und yfinance als Rollen, Auswahl per Konfiguration (`e6ca003`)
- vertikaler Lauf Registry -\> Core -\> REST, beide Ladewege (`e35d190`)
- fuenf Befunde aus Codex-Runde 3, inklusive Installationsweg (`adcb505`)
- CSV-Profil mit derselben Pruefstrecke (T-37) (`d313318`)
- Union durch Vertrag, Plugins, Adapter und Schema (`b9078dc`)
- Identitaet als ein Feld mit diskriminierter Union (`6c9d02e`)
- Repository und Services auf die Union (`56c9fe8`)
- Cache-Weg und Test-Doubles auf die Union (`cdd6ef9`)
- identity im Vertragsartefakt statt ticker/mic/isin (`740bcd4`)
- Konfliktmeldung und Aufnahmeweg auf die Union (`94fd38c`)
- identity auch in den veroeffentlichten Fixtures (`d71f920`)
- der duenne vertikale Pfad — ein Paar kommt herein (`df279d9`)
- eine Fehlerform statt zweier, und die Kennung im Katalog (`2940f64`)
- die Waehrung des Paars gehoert zur Identitaet (Matrix #7) (`d39ce87`)
- quote\_unavailable als Zustand, nicht als Fliesstext (`516b53f`)
- die Anleihe kommt ohne Kurs in den Bestand — Pfad vollstaendig (`2f0de62`)
- die Union ist an den Raendern genau (Codex P1 #4) (`296fd98`)
- BTC-EUR kommt durch die \*\*reale\*\* Kette (Codex P0) (`65e312b`)
- eine fuenfte Antwort fuer "erkannt, aber nicht gefuehrt" (`5b3c406`)
- Name und Gattung werden Pflichtfelder (T-38) (`e108801`)
- die REST-Zusage zieht mit — Name und Gattung garantiert (`1920e91`)
- ein Plugin, eine Datei, fuenf Rollen — vier CSV-Quellen entfallen (`f34cc3f`)
- der Smoke bekommt sein YAML-Profil, die Doku zieht nach (`6494064`)
- Kurs- und History-Kaskaden ausfuehren (`35979d8`)
- konfigurierte Quellen als Kaskade abfragen (`6b734cb`)
- YAML als echten Online-Fallback verdrahten (`115ac6c`)
- die Statuszeile nennt die Kursquelle (`50b7341`)
- die Diagnose misst die konfigurierte Kette (T-46) (`9e97d24`)
- Sicherung, Manifest und Liste (T-47 Runde 1a) (`c56c7b6`)
- Wiederherstellen pruefen, vormerken, beim Start einloesen (T-47 1b) (`0e6ca65`)
- Sicherungen im Dashboard anzeigen und wiederherstellen (T-47 UI) (`b0f5280`)
- eine geaenderte Fachdatei wirkt ohne Neustart (T-48) (`a9d66a0`)
- beide Quellenprofile als Vorlagen unter examples/ (T-52) (`d9819c0`)
- das Gate legt die Sicherung an, zu der es raet (`7b8d3bc`)
- Plugin-Felder in REST und Dashboard durchreichen (`abda3c9`)
- Kompatibilität über Plugin-data\_version prüfen (`ac49828`)
- merge plugin MIC declarations into intake and REST (`0336d10`)
- Plugin-Handelsplätze dynamisch anzeigen (`7e70827`)
- expose active exchange coverage (`2c1d01b`)
- validate exchange coverage during asset intake (`d7b4ab3`)
- ergänze Projektlinks und plane Aufnahmeentscheidung (`11e77fa`)
- bestätige abweichendes Listing vor dem Speichern (`9c1eb3d`)
- Datenmigration vor dem Fachbetrieb ausführen (`37c9025`)

### Fixes

- das fehlende Symbol für das CA-Listing erzeugen (`fb96b5d`)
- bekanntes Instrument beim Refresh nicht neu auflösen (`b7a08f4`)
- Gattung beim Refresh mitgeben, sonst fällt der ETF-Schutz aus (`7011b95`)
- unbekannte Gattung gilt nicht mehr als vollständige Metadaten (`1222c4f`)
- Yahoo-Fallback nimmt das Listing der bevorzugten Börse (`f6c5b28`)
- Fortschrittsbalken sitzt an der Oberkante der Seite (`5c094f8`)
- fünf Fehler aus dem Code-Review behoben (`5ec9c37`)
- Befunde der Codex-Review eingearbeitet (`399dbd5`)
- Drei stille Fehler im Antwortpfad behoben (T-17) (`84c9c2d`)
- Codex-Befunde aus Runde 1 zu T-17 eingearbeitet (`1a2f2bd`)
- Negativ-Fixtures muessen ihre Verletzung nachweisen (T-24) (`9d01750`)
- Waehrungspflicht auch im Cache, Schnappschuss folgt Verweisen (T-24) (`f10f45e`)
- Composite reicht den Kontext bis zum Abruf durch (T-18) (`69e18c1`)
- Diagnose wertet alle vier Antwortarten aus (T-20) (`34cf386`)
- Bereinigung zerstoert keine echten Listings mehr (T-21) (`48cdaf9`)
- Nur bewiesene Gleichheit fuehrt zusammen (T-21) (`7da4aae`)
- Pruef-Oracle rechnet vorwaerts statt sich selbst recht zu geben (T-21) (`d6c4c19`)
- Sammelcode faellt auf, leerer Lauf gilt nicht als bestanden (T-21) (`92ee6a2`)
- Widerspruechlicher Status wird geheilt statt konserviert (T-21) (`4b7a88a`)
- Echter MIC ist Bedingung, kaputter Status kostet keine Zuordnung (T-21) (`3148d09`)
- MIC-Schreibweise wird geprueft, nicht nur der Sammelcode (T-21) (`62dcfd2`)
- MIC-Pruefung mit fullmatch, Smoke bekommt eigenes Orakel (T-21) (`be5f38d`)
- jeder Aufnahmeweg erzeugt die Identitaet (T-21, Runde 3) (`c6f69a9`)
- geteilte Aussengrenzen und Bezeichner-Bereinigung (T-21, Runde 4) (`3cc223d`)
- Resolver-Handoff vollständig bereinigen (`1ea5936`)
- Test-Helfer typisieren und Testaufbau richtig beschreiben (`806c1a1`)
- Alias optional, Provenienz als diskriminierte Union (`083414c`)
- Boersenauswahl unterscheidet aliaslose Plaetze (`43003a9`)
- Identitaetsindizes brechen den Start einer Alt-Datenbank nicht mehr (`638e9cc`)
- Bestaetigung startet den Scheduler (`d361fbc`)
- drei betriebsgefaehrdende Fehler aus Codex-Runde 30 (`d06a6a1`)
- gescheiterter Scheduler-Start meldet keinen Normalbetrieb (`21865c0`)
- der Riegel wird eine Zustandsgroesse statt dreier Flags (`2c9f454`)
- der Wiederholungsweg zeigt nicht mehr den ausstehenden Umzug (`7d9c671`)
- Eingabeidentitaet, Vertragspaket und benannter Suffixkonflikt (`c04a36b`)
- Konfliktpfade, Vertragspaket und zwei DRY-Befunde aus Runde 42 (`385b819`)
- Identitaetskonflikt als typisierter 409 und eine Source of Truth (`36d54ce`)
- vier Befunde aus Codex-Runde 1 zu T-22 (`d5bb327`)
- vier Befunde aus Codex-Runde 1 zu T-27a (`db53189`)
- vier Befunde aus Codex-Runde 2 zu T-27a (`d9ad4ad`)
- Integer-Grenze aus Codex-Runde 3 an drei Fundstellen (`f1254fe`)
- drei Befunde aus Codex-Runde 4 zu T-27b (`cd3e2f3`)
- sechs Befunde aus Codex-Runde 2 (`4e23cde`)
- vier Befunde aus Codex-Runde 4 (`d4f9036`)
- drei Befunde aus Codex-Runde 5 zu T-23 (`a9e49f9`)
- fuenf Befunde aus dem UI-Lauf T-35 (`405d659`)
- vier Befunde aus Codex-Runde 1 zu T-36 (`27ffe81`)
- Erklaertexte im Aufklappbereich nennen keine Quelle mehr (`0094d02`)
- sieben Befunde aus Codex-Runde 2 (`cc0f028`)
- vier Restbefunde aus Codex-Runde 3 (`c44b932`)
- Snapshot nach \`extra=forbid\` auf den Identity-Modellen (`56c2f80`)
- Kit und Loader pruefen dieselbe Schranke (Codex P1 #5) (`c3eab35`)
- eine leere Deklaration heisst nichts, nicht alles (P1 #3) (`3cba9f0`)
- die Datei-Kursquelle deklariert ihre Gattungen (`129bd2a`)
- leere Deklaration und Quellenausfall (Codex #2 und #3) (`e471e58`)
- die Metadatenkaskade fragt die Deklaration (Codex #4) (`7975369`)
- die fuenfte Antwort durch alle vorhandenen Verbraucher ziehen (`ffb3ee7`)
- vollstaendige Feldauskunft und Leerraum als fehlender Wert (`34930da`)
- unnoetigen Inhaltshelper entfernen (`1a1466a`)
- beim Laden wirklich validieren, Zusagen auf das Machbare bringen (`3e97a9e`)
- die fuenf Rollenvertraege erfuellen — und den Lade-Rand schliessen (`b464471`)
- die Formgrenze einmal vollstaendig, statt Einzelfaelle nachzureichen (`1c70425`)
- die Validator-Schicht zu Ende verdrahten (`7a3e90b`)
- der geprueste Wert ist auch der gespeicherte (`d4e01b3`)
- die Herkunft nennt die Quelle, die geantwortet hat (`0bb5c20`)
- die neuen Formen ueberleben Migration, Gattung und Drilldown (`bdedd8e`)
- die Regel einhalten, die das Beispiel lehrt (`1110d76`)
- vier Anzeigebefunde aus dem Browserlauf — und der Riegel dahinter (`288c527`)
- das Caret bekommt seine eigene Spalte (`13d4652`)
- das Caret behaelt seine Kantenlaenge (`35ddf27`)
- dieselbe Regel in beiden Ansichten, die Typregel an einer Stelle (`d3f1949`)
- der Strich traegt seinen Grund selbst (`100bff5`)
- der Klick auf den Strich endet am Strich (`66d887e`)
- der Klick auf den Strich oeffnet den Kursverlauf wie die ganze Zeile (`37891a0`)
- der Strich tut dasselbe wie das Symbol an seiner Stelle (`be8f10d`)
- der Hinweis steht einmal im Spaltenkopf statt in jeder Zeile (`e7bbd03`)
- ein Bindestrich als Platzhalter, aus einer Quelle (`22ea317`)
- der Platzhalter hat ueberall dieselbe Breite (`c6f5001`)
- eine Regel je Fall, und die Caret-Regeln zurueck (`09f37d0`)
- die Statuszeile nennt die Kurskette, nicht ihren Kopf (`f8e0fda`)
- Laufzeitkette in Quellenkommentaren korrekt erklaeren (`1f1fbb7`)
- 404 und 502 sagen, was sie meinen (`cc7cafc`)
- das ISIN-Format kommt oben an, nicht unter \`detail\` (`5668dc7`)
- sieben Wege, drei Formen — der 422 wird vollstaendig zugesagt (`f51393a`)
- \`detail\` ist in der Fliesstext-Variante Pflicht (`2a68c5c`)
- der Fonds gehoert nicht in die Fallback-Vorlage (`ee468b7`)
- Fallback-Vorlage auf aktuelle Regel begrenzen (`5295e98`)
- die fuenf Antwortarten behalten ihre Bedeutung (T-46 R2) (`5d88d8b`)
- parallele Sicherungen serialisieren (T-47 Runde 2) (`aa239fb`)
- Quelle schuetzen, Fehlerzustand benennen, Herkunft erhalten (T-47 1b R2) (`a904d42`)
- Fehlerzustand ohne pending\_restore, Nutzerweg im Orakel (T-47 1b R4) (`e898f7a`)
- Fehlerwege aus dem Katalog, Bestaetigung sperren (T-47 UI R2) (`e9221bc`)
- Passungsgrund sprachneutral als Kennung (T-47) (`2f70655`)
- backup\_not\_found ist keine Passungsursache (T-47) (`47966f6`)
- gestoerte Datei liefert keinen alten Wert als aktuellen (T-48 R2) (`4186cc8`)
- eine abgelehnte Signatur wird nicht gemerkt (T-48 R3) (`08214cf`)
- ein offener Grund sperrt den Signatur-Fast-Path (T-48 R4) (`e57ab4c`)
- das Analysefeld zeigt seinen Platzhalter wieder (T-50 Phase B) (`475e72a`)
- der API-Test oeffnet die Betriebsdatenbank nicht mehr (T-55) (`0bebb89`)
- jedes Profil zeigt auf seine eigene Fachdatei (T-52 R2) (`db83ac3`)
- ein Papier mit Boersensuffix laesst sich wieder aufnehmen (T-54) (`a2e65ad`)
- Boerse, Ablehnung und Ausfall im Suffixweg (T-54 R2) (`ede5c3a`)
- auch ein Treffer mit fremder Gattung wird abgelehnt (T-54 R3) (`c142f17`)
- der Analyzer komponiert keinen Satz mehr (T-53, Variante A) (`05823a7`)
- Identitaetskennungen finden ihren Satz auch im Aufnahmeweg (`a2b33b0`)
- Toast-Titel folgt dem Sprachwechsel (`cb33dcb`)
- Relative Quellenprofile und Yahoo-Langnamen nutzen (`d7afe20`)
- Detailfelder ohne doppelte Zeitangaben erklären (`53d8d9f`)
- Überflüssige Hinweise an Detailfeldern entfernen (`fe323ff`)
- Feldherkunft nur im Tooltip anzeigen (`8bf2d53`)
- Feldschema bei Quellenausfall erhalten (`c0c859f`)
- Herkunfts-Tooltip am Feldanfang ausrichten (`a97bf2c`)
- Störende Herkunfts-Tooltips entfernen (`cb14e4b`)
- Rotes Löschsymbol neben dem Textfeld halten (`2a38254`)
- Abstand zum Löschsymbol verkleinern (`5a11ddb`)
- Fondswährung kompakt neben dem Betrag anzeigen (`31580b6`)
- Fondsvolumen ohne feste Währung beschriften (`02afd8c`)
- Feldbeschriftungen von Detailwerten abheben (`84f60ff`)
- Kleinere Schriftstufe für Feldlabels verwenden (`009725f`)
- Währung beim Fondsvolumen auswählbar machen (`983e659`)
- Gesamtkostenquote um TER ergänzen (`f9cb30b`)
- Manuelle Detailwerte einheitlich rechts löschen (`8f428d9`)
- Veraltete Kennzahlen ohne Detaildeklaration ausblenden (`aa680cc`)
- App-Suffix mobil hervorheben (`1814232`)
- MIC und App-Suffix durchgehend einfärben (`e427013`)
- Unübersetzte Servertexte aus Fehlermeldungen entfernen (`1985037`)
- address coverage review findings (`f3b383b`)
- preserve error contract rationale and naming (`b10e110`)
- Sammelcodes durch konkrete MICs ablösen (`1166745`)
- beende Rückfrage an bevorzugter Börse (`13ef760`)
- clarify exchange choice with original input (`8099fc6`)
- bestätigte Dialoggestaltung übernehmen (`41085c3`)
- laufenden und fehlgeschlagenen Start unterscheiden (`16cf3d3`)
- Docker-Quellenprofil ins Startvolume schreiben (`aaf48fd`)
- Beispielwerte ohne Inline-Kommentare lesbar machen (`b08a583`)
- Dashboard beim amd64-Build nativ bauen (`47049e9`)
- Lizenz und Quellverweis im Image bereitstellen (`bb99413`)
- Buildartefakt und Lizenzen automatisch prüfen (`768f312`)
- Vorgemerkte Änderungen vor dem Build abweisen (`6c04622`)
- Alten Push-Nachweis auch bei Tagfehler löschen (`7dbf5d8`)
- Nur geprüfte Einzelplattform-Images freigeben (`eeb9c2e`)

### Other changes

- Zielplattform im Makefile festschreiben, x86 als Vorgabe (`33ebd40`)
- Test-Target ergänzt und Konfig-Leck in Kindprozesse geschlossen (`6ee6bbe`)
- OpenFIGI-Wissen zieht zum Provider (T-21, Teil 2b) (`556c23d`)
- eine Boersenableitung fuer Auswahl und Identitaet (`192ac94`)
- QuoteResponse-Aufrufe auf die Identitaets-Union falten (`735acbf`)
- eine Weiche statt dreier Fassungen (`ea2e1f1`)
- T-37 auf den abgespaltenen Umfang zurueckschneiden (`472a5e9`)
- Pruefdaten zu den Tests, Betriebsvorlagen ins Repo (`f24354f`)

### Documentation

- Screenshots und README für 0.6.0 — Oberfläche auf Englisch (`1b2bb35`)
- Design für das Plugin-System — deklarativ und als Code (`5117084`)
- nur Python-Plugins — der deklarative Weg entfällt (`a43364a`)
- Runde 2 der Codex-Review eingearbeitet, Spec wird Rückkanal (`cf6bf42`)
- Runde 3 — StockPortfolio ist ein Konsument, das ändert T-21 (`bd9ae47`)
- Begründung für den REST-Vertrag korrigiert (`0b52f2a`)
- Runde 4 — Core geschlossen, Details offen; Profilwechsel als T-25 (`1d423bd`)
- Runde 5 — listing\_id, abfragbarer Vertrag, T-26 angelegt (`9f406c0`)
- Runde 6 eingearbeitet, T-27 für die Test-Infrastruktur (`4259c8d`)
- Runde 7 — Testbarkeit beantwortet, T-27 geschnitten (`d94c249`)
- Runde 8 — Ticket-Schleife aufgelöst, Crash-Matrix nachgetragen (`b79a1cd`)
- Frage zur generation\_id an Codex, T-35 ist committet (`15771c0`)
- Runde 9 — Generationstransport entschieden (`cf91985`)
- Runde 10 — Ticket-Schleife entfernt, vier Begriffe geschärft (`c98c527`)
- Runde 11 — auch die Generationsbestätigungen können sich überholen (`0e4c501`)
- Runde 12 — Single-Flight gewählt, T-35 neu nummeriert (`99d9036`)
- Entwurf abgenommen — Umsetzung kann beginnen (`2907004`)
- T-21 Teil 3 entworfen — Kombination im Vertrag statt Handzuordnung (`f65dfcc`)
- T-21 Teil 3 ueberarbeitet — Alias, Waehrung und Inventur berichtigt (`7321bfc`)
- T-21 Teil 3 Runde 11 — Exchange-Descriptor statt Laengenregel (`72f2b8a`)
- T-21 Teil 3 Runde 12 — ein Alias, getrennte Sammelcodes, POST (`8904093`)
- T-21 Teil 3 Runde 12 an Codex uebergeben (`9211a74`)
- Entwurfsrunden im Automationsvertrag geregelt (`8f0e9b4`)
- T-21 Teil 3 Runde 14 — Erfolgsvertrag und eine Mitgliedschaft (`fecd40d`)
- T-21 Teil 3 Runde 15 — IntakeResult und atomare Vertragsgrenze (`fb1bc55`)
- T-21 Teil 3 Runde 16 — nullable Identitaet und created aus der Transaktion (`1dca99e`)
- T-21 Teil 3 Runde 17 — keine halbe Identitaet mehr (`201c960`)
- T-21 Teil 3 Runde 18 — Meldung vor Datenverlust, Ticket entwidersprochen (`c9d6670`)
- T-21 Teil 3 Runde 19 — zweiphasige Migration, Ticket einstimmig (`20a4422`)
- T-21 Teil 3 Runde 20 — Pending-Guard, /ready bleibt gesund (`5970806`)
- T-21 Teil 3 Runde 21 — /ready bleibt 503, Allowlist nach Pfad (`28ba9f9`)
- T-21 Teil 3 Runde 22 — Allowlist konkret, /operational, 2A/2B (`a9fde37`)
- T-21 Teil 3 Runde 23 — Static-Allowlist abgeleitet, Vite-Proxy ergaenzt (`fd79566`)
- T-21 Teil 3 Runde 24 — / ist ein Alias, keine Datei (`c5d0388`)
- strengerer /quote?symbol= wandert nach Uebergabe 2A (`b5044c3`)
- der Diagnosevertrag nennt alle vier 503-Gruende (`22735a1`)
- Plugin-MVP vor Folgearbeiten priorisieren (`c3f72f5`)
- T-22 freigegeben, Arbeit an T-27a aufgenommen (`11d8009`)
- Restprosa des Offline-Modells entfernen (`08814ff`)
- Orakel und Verdrahtung trennen — und was die Orakel entschieden haben (`08acf51`)
- T-31 Runde 5 zurueckgeben (`bf99282`)
- den Vertrag propagieren — Beispiel, Pflichtfelder, Contract-Kit (`96b3184`)
- Scope-Unterbrecher spezifizieren (`d9653f0`)
- Scope-Spec formatieren (`4f428fc`)
- Scope-Guard-Umsetzung planen (`a07b836`)
- Scope-Guard als umgesetzt markieren (`2b47b53`)
- T-37 Rollenvertrag begrenzt zurueckgeben (`e727932`)
- englischer Autorenleitfaden mit lauffaehigem Beispielpaket (`951f866`)
- T-50 Runde 5 — Waechter raus, WAL-Ursache belegt, vier Drains (`62127bf`)
- das dritte Quellenprofil entfaellt (T-52 R3) (`14a270f`)
- T-54 Scope-Checkpoint — zweiter Defekt blockiert Verify 2 (`1370cfe`)
- T-53 Scope-Checkpoint — 26 Stellen schreiben den Text, nicht eine (`f9e27b1`)
- Review des Agenten-Workflow-Serverentwurfs (`ef265a4`)
- context\_budget als gesetzte Grenze, nicht als Fensteranteil (`34314ec`)
- Runde 2 zur Stellungnahme, acht Punkte je Befund (`fa07047`)
- Runde 3 zum Kanban-Schnitt, acht Befunde (`b7407f1`)
- Runde 3, Nachtrag mit Mikes Entscheidungen (`73cf97d`)
- Antwort auf Codex' Stellungnahme, Konsolidierung als Vorschlag (`4efbd8b`)
- K-01 bis K-04 in den Vorschlag, Herkunft der Regeln getrennt (`61a8aab`)
- Rueckmeldung an Codex zum Reviewvorgehen (`d83e53d`)
- data\_version in Beispielplugins explizit zeigen (`6d85046`)
- Ticket verwerfen, Bestandsschutzregel nach T-30 uebernehmen (`35a7545`)
- define T-30 contract and scope checkpoint (`d0e6ad0`)
- MIC-Regeln und Prüfbeschreibungen korrigieren (`f0fb8c8`)
- MIC-Vertrag ohne Ablösungshinweis beschreiben (`4bacaf2`)
- T-67 Runde 1 mit changes\_requested beantworten (`56ffe1f`)
- kleinen Migrationsablauf zur Umfangsprüfung vorbereiten (`b2abac0`)
- Paketversion und Startriegel aktuell beschreiben (`fdd3312`)
- unabhängige Freigabe dokumentieren (`a386a47`)
- Ticket aktualisieren und abschliessen (`c1ce421`)
- Einstieg auf den fertigen Stand bringen (`debb3d1`)
- Verweise auf die verschobenen Dateien anpassen (`3d01098`)
- Relative Links im Archiv vervollständigen (`d76ac27`)
- Ticketregeln und Projektdokumentation konsolidieren (`778e449`)
- AGPL-Pflicht in Alltagssprache erklären (`216466a`)
- AGPL-Nutzung und MIT-Ausnahmen klarstellen (`3b0f817`)

## v0.6.0+260819.1053.222ed — 2026-08-19

ETF-Extras im Detailbereich, Datenverlust-Fehler behoben

### Features

- make status zeigt Git-Status der Workspace-Repos (`452d170`)
- Volatilität aus akkumulierendem EOD-Cache statt pro Fetch neu laden (`d7426c5`)
- QuoteAnalyzer für Stage-Timing eines Live-Fetch (`3a9686b`)
- GET /analyze-Endpoint für Stage-Timing (`250f105`)
- useAnalysis-Composable + analyzePath (`b259bf1`)
- Analyse-Tab mit Stage-Timing-Panel (`83aff1e`)
- weltweite Börsentabelle + OpenFIGI micCode/exchCode-Auflösung (US-Composite) (`5075d90`)
- strict\_exchange-Schalter (kein Fallback → 404) + /env (`dff90fe`)
- GET /exchanges als eine Quelle der Wahrheit für Börsen (`e761368`)
- FxRate-Modell + yfinance fetch\_fx\_rate + fx\_ttl\_hours (`672aaab`)
- fx\_rates-Cache + CachedFxService (TTL, serve-stale) (`add3577`)
- GET /fx-Endpoint (Validierung, 422/502) (`1729bee`)
- Börsen-Panel datengetrieben (/exchanges) + strict\_exchange sichtbar (`0745a4a`)
- Devisen-Tab (FxPanel) über /fx (`1850317`)
- nur europäische UCITS-ISINs scrapen, nicht-europäische überspringen (`aee2c84`)
- formatDateTime-Util für lokalisierte Zeitstempel (`26f747e`)
- currenciesFromExchanges-Util (dedupe, sort, GBp→GBP) (`d0c4fdd`)
- FxPanel Rate auf 3 Stellen + formatierte Kurszeit (`081d166`)
- FxPanel Währungs-Dropdowns aus /exchanges (GBp→GBP) (`522be21`)
- Header-Navigation mobil als Hamburger-Drawer (`f5037d8`)
- Environment-Tab erklärt Config-Herkunft und Strikte Börse (`23a4c5e`)
- Kurs-Graph zeigt %-Veränderung (Achse, Badge, Tooltip) (`1260294`)
- Devisen — konkreten Betrag umrechnen (`781b699`)
- useHashTab parst adressierbare Settings-Reiter (T-11a) (`6ab21b8`)
- SettingsPanel mit adressierbaren Reitern (T-11a) (`3ff915a`)
- #/settings rendert SettingsPanel (T-11a) (`facd0e2`)
- Hauptmenü auf 4 Arbeitsbereiche + Zahnrad statt DE/EN (T-11a) (`d59be94`)
- Hauptmenü linksbündig + #/settings-Hash normalisieren (T-11a) (`d91848c`)
- useIsCompact — md-Grenze als Composable (T-11c) (`8aebb47`)
- InstrumentCard für die mobile Kartenliste (T-11c) (`1e98ee9`)
- Assets unter md als Kartenliste + Sortierleiste (T-11c) (`bc35625`)
- Sortierung auch mobil persistieren (T-11c) (`8256f9c`)
- Loeschen eines Assets bestaetigen lassen (T-11i) (`60aac2b`)
- auf ux-foundation und Naive UI umgestellt (T-12) (`67af83a`)
- native Bedienelemente durch Naive UI ersetzt (`f4e2539`)
- Zustandsmeldungen als Toast, Dialoge auf NModal (T-13) (`02b120d`)
- „Alle aktualisieren" in die Kopfzeile, Meldungen darunter (`3566518`)
- Erklärungen am Begriff statt Beitext (T-13, aus T-11e) (`5378eb0`)
- Kennzahlen von Hand nachtragen — DB und Endpoint (T-09) (`dd7a7b1`)
- Kennzahlen an Ort und Stelle nachtragen (T-09) (`bbf25c3`)
- Spalten für alle ETF-Extras und deren Overrides (`2514a04`)
- alle acht ETF-Extras im Override-Modell (`7af3b08`)
- Endpoint nimmt alle acht Kennzahlen entgegen (`e7e5af4`)
- Fondsdomizil holen, Fondswährung getrennt führen (`0636fe4`)
- Kennzahlen-Editor mit Entfernen für verdeckte Werte (`d80b09a`)
- Schublade mit allen acht ETF-Kennzahlen (`29e8f74`)
- Symbol und Name öffnen die Schublade in der Tabelle (`8c74bba`)
- Kartenliste nutzt dieselbe Schublade wie die Tabelle (`23a14dc`)
- Vorschlagslisten der Schublade einmal oben bilden (`935a045`)
- Schublade erklärt sich immer, nicht nur im Ausnahmefall (`5c2d97f`)
- Schublade nennt die Quelle der Kennzahlen (`3df83fd`)
- Escape schließt die Schublade (`7dd389d`)

### Fixes

- finale Fixwave nach Code-Review – Volatilität, Cleanup, UX (`8244fe4`)
- unbekannte Börse löst mit XETR-MIC statt Original-Key auf (`b27393f`)
- review-fixwave for exchanges panel and FX convert (`e64ca2b`)
- Dev-Proxy für /exchanges, /fx, /analyze durchreichen (`fb0f277`)
- Header-Breakpoint 1280px und ☰ links (`b2a515f`)
- Analyse-Dropdown auf Mobile nicht mehr über den Rand (`1aabbaa`)
- Chart-Flächenfarbe nach Token-Umstellung reparieren (T-11b) (`19601b4`)
- Karten-Fußzeile umbrechen lassen — 44px-Ziele passen sonst nicht (T-11c) (`4553fbc`)
- Sortier-Auswahl auf 44px Trefferflaeche (T-11c) (`9f9644b`)
- Chart-Dock-Werkzeugzeile umbrechen lassen (T-11c) (`bdda62e`)
- Sortier-Auswahl mit Platzhalter und sichtbarer Beschriftung (T-11c) (`12636fc`)
- Zeitraum-Auswahl im Dock bricht um statt abzuschneiden (T-11c) (`2487d0d`)
- Sortierzeile in die Ueberschriftenzeile (T-11c) (`7cd09b4`)
- Zeitraum-Knoepfe im Dock auf 44px Trefferflaeche (T-11c) (`505ebe1`)
- eine Sorte Knopf — eigenes CSS auf Naive-Komponenten entfernt (`9292aae`)
- Altlasten der Marke entfernt, Plakette und FavIcon auf ein Motiv (`085fa14`)
- Thesaurierung lässt sich wieder auf jeden Zustand stellen (`ef98e17`)
- in jeder Kurs-Antwort wirksam, nur in Lücken pflegbar (`3f292a5`)
- englische Bezeichner in der Migrations-Hilfsfunktion (`7bfe7f7`)
- Validierungstest auf Task 2 zuschneiden, Endpoint-Tests lockern (`fe36404`)
- lokale Variable in Test auf Englisch umbenennen (`a976054`)
- Textfelder im Editor als Auswahl mit freier Eingabe (`30b76f0`)
- Vorschläge auch mobil an die Kartenliste durchreichen (`7971fc7`)
- Wert bei gesperrten Feldern anzeigen (`3ae5c04`)
- Schublade nennt den richtigen Grund für die leere Quelle (`75f4b46`)
- getippte Fondswährung in Großbuchstaben übernehmen (`e5531b6`)
- Escape schließt erst die Auswahlliste, dann die Schublade (`b95d898`)
- Pfeil sitzt mittig in der Zeile und ist größer (`a1cdefa`)
- Metadaten überleben Duplikat-Merge und Provider-Ausfall (`07848d3`)
- unbrauchbare Zahlen, geratene Aussagen und ein blinder Healthcheck (`91ed077`)
- Symbole, Zeitgrenzen und Statuscodes prüfen statt durchreichen (`62a0444`)

### Performance

- den ungenutzten Gettex-Kurs nicht mehr mitholen (`7eb59bb`)

### Other changes

- inkrementelle EOD-Sync in wiederverwendbare DailyCloseSync ziehen (`0208dc0`)
- TabKey auf finale Arbeitsbereiche + Settings bereinigt (T-11a) (`1295824`)
- Nav-Icons an ux-standards angleichen — Schieberegler statt Zahnrad, Globus für Assets (T-11a) (`c17ef92`)
- Börsen-Icon als Kurstafel; veraltete Zahnrad-Kommentare (T-11a) (`4094aee`)
- Theme-Paletten als RGB-Tripel + ux-standards-Token (T-11b) (`842e491`)
- $color-\*/$health-\* auf Token, token()-Funktion (T-11b) (`20c59bb`)
- hartkodierte Farben auf Token (T-11b) (`3d3fd0a`)
- color-mix durch token(--x, alpha) ersetzt (T-11b) (`1b35029`)
- ISIN-Editor aus der Tabelle herausgezogen (T-11c) (`dc44acc`)
- mobile Sortierung als leise Textzeile statt Formularleiste (T-11c) (`e41b6ac`)
- Lage der Meldungen aus dem Fundament übernehmen (`9c300f2`)
- Overrides über OVERRIDE\_FIELDS statt Einzelparameter (`866d83f`)
- englische Bezeichner in neuem Overrides-Code (`e4c997a`)
- Tabelle zeigt Kennzahlen nur noch an (`6aacb48`)
- Override-Modell auf alle acht Felder erweitern (`5a1e437`)
- repository.py auf englische Bezeichner (`c02958c`)
- OverrideField aus OVERRIDE\_FIELDS ableiten (`25f86b8`)
- InstrumentOverrides aus OVERRIDE\_FIELDS ableiten (`e12f833`)
- Feldbeschriftungen an einer Stelle (`b3485b5`)
- Pfeil und Erklärzeichen kommen aus dem Fundament (T-16) (`d913827`)
- „Schublade" heißt jetzt „Detailbereich" (`41a35d4`)

### Documentation

- README auf Englisch + Screenshots für README und CA-Template (`78101aa`)
- Excel-Beispielmappe mit Power-Query-Anbindung hinzugefügt (`ee10c6a`)
- Design für Analyse-Tab + Volatilität aus akkumulierendem EOD-Cache (`6d22a2a`)
- Implementierungsplan Analyse-Tab + EOD-Volatilität-Cache (`9530de1`)
- Design für weltweite Default-Börsen + FX-Endpoint (`52c7d55`)
- Währungs-Spec um UI (datengetriebene Börsen + Devisen-Tab) und FX-Semantik ergänzt (`df74da5`)
- Implementierungsplan Währungen (weltweite Börsen + FX, Backend + UI) (`5da4f2e`)
- Ticket-Board (\_tickets) sowie FX-Spec und -Plan ergänzen (`d62bfdf`)
- T-05 (Responsive-Header) nach solved; Spec und Plan ergänzen (`5a36a75`)
- T-11a — Design Navigation entrümpeln + Einstellungsseite (`66b4102`)
- T-11a — Implementierungsplan Navigation + Einstellungsseite (`f60887d`)
- T-11b — Implementierungsplan Token-Aliase (`8e36fe6`)
- T-11c — Implementierungsplan mobile Kartenliste (`3355e15`)
- T-11d — Implementierungsplan elf Paletten (`307c6bc`)
- T-11d auf dreizehn Paletten umgeschrieben (`743be12`)
- ETF-Extras vollständig nachtragen + aufklappbare Zeile (`a5c1f3b`)
- Implementierungsplan für ETF-Extras und Schublade (`db65984`)
- Namensregel am Bestand ausrichten, Helfer englisch (`0c75db1`)
- Rundlauf-Test von Task 2 nach Task 4 ziehen (`47ee780`)
- DRY als globale Vorgabe, nicht nur als Sonderfall (`d9cc73b`)
- Bezeichner ausnahmslos englisch, auch lokale (`90fc5c4`)
- deutschen Testbezeichner im Task-5-Block ersetzen (`ba7a3cb`)
- Übergabe für T-15 — Stand, offene Punkte, Urteile (`4b24802`)
- Übergabe nachgezogen — Branch ist nicht mergefähig (`4de0462`)
- Verweise auf die gelöschte ManualMetric.vue klarstellen (`67b5de9`)
- Betriebsmodell und Readiness im README (`3bf1f66`)
- Übergabe zu T-15 entfernen — die Einheit ist gemerged (`ed089e2`)

## v0.5.0+260715.1816.8829a — 2026-07-15

Chart-Dock, Copy-Fallback ohne https, dezente Scrollbars

### Features

- Kurshistorie als Dock am unteren Rand (`9d1f30c`)
- Scrollbars dünn und nur beim Scrollen sichtbar (`7df461b`)

### Fixes

- Kopieren funktioniert auch ohne https (Unraid) (`0cf017c`)

## v0.4.0+260715.1234.edcb6 — 2026-07-15

Spalten-Sortierung, Environment-Hinweis zum Auto-Refresh, sofortige Container-Logs, CA-Template auf :latest

### Features

- Hinweis auf automatischen Kurs-Update im Environment (`fff7680`)
- Spalten-Sortierung in der Assets-Tabelle (`9136741`)

### Fixes

- Container-Logs erscheinen sofort (PYTHONUNBUFFERED) (`4b680fb`)

### Other changes

- Template pinnt :latest statt exaktem Build-Tag (`58d9826`)

### Documentation

- Unraid-Template-Install als Hint (`fcd928e`)

## v0.3.0+260715.1136.9ac04 — 2026-07-15

Swagger-UI dark, DE/EN-Umschaltung (vue-i18n), Unraid-Template-Automatik

### Features

- Template folgt dem Image-Tag automatisch nach jedem Push (`c4b02a5`)
- Swagger-UI in Dark-Optik, ReDoc entfernt (`e0400b7`)
- DE/EN-Umschaltung mit vue-i18n (`1526dac`)

### Fixes

- JSON-Modal kopiert vollständige URL statt nur den Pfad (`2d017d2`)
- Sprach-Umschalter näher an die Navigation gerückt (`b6faba1`)

## v0.2.0+260715.1041.cf4ea — 2026-07-15

Versionen gleichgezogen

### Features

- Container-Template für Unraid hinzufügen (`316e56f`)
- PNG-Icon für Community-Applications-Kompatibilität (`1a64d24`)

### Fixes

- Versionen pinnen — Build-Abbruch durch pip-Backtracking behoben (`0be5c12`)
- Datenlücken, verlorene Cache-Kurse und Refresh-Kollisionen behoben (`3f0a0b9`)
- Chart-Races, unsichtbare Fehler und URL-Encoding behoben (`e4d52f5`)

### Performance

- BuildKit-Cache-Mounts für npm/pip + UTF-8-Locale (`189b815`)

### Other changes

- Registry-Login-Logik in BashLib auslagern (`45319f8`)
- totes API\_KEY-Setting entfernt (`67817c1`)
- pyproject.toml als Versions-Quelle statt VERSION-Datei (`679e17e`)

### Documentation

- Template-Beschreibung und Parameter auf Englisch umgestellt (`1722fd9`)
- TZ-Default UTC + OpenFIGI-/Timezone-Hinweise in Overview (`433967d`)

## v0.1.0 — 2026-07-13

Release v0.1.0: Single-Container-Deployment (Backend serviert Dashboard) + build.sh

### Features

- StockInfo-Grundgerüst mit REST-Health-Endpoint und Makefile-Steuerung (`e5947bf`)
- ISIN-/Symbol-Kursabfrage mit OpenFIGI-Xetra-Auflösung und justETF-TER (`8bfd6de`)
- Kurs-Endpoints mit SQLite-Cache (Lazy-TTL), Stale-Fallback und Historie (`313e21d`)
- periodischer Hintergrund-Refresh aller bekannten Instrumente (`42a7b7d`)
- Dashboard-Response-Modelle (InstrumentSummary, EnvInfo, RefreshResult) (`fe010f4`)
- Instrumentenübersicht mit letztem Kurs und Löschen per ISIN (`6a31c82`)
- refresh\_one, Instrumentenliste, Löschen + CORS-Origins-Setting (`79696c8`)
- Dashboard-Endpoints (instruments, env, refresh, delete) + CORS (`c748b9f`)
- Vue+Vite+TS+SCSS-Gerüst (`b2d3695`)
- Typen und typisierter API-Client (`ef70098`)
- Composables für Instrumente, Environment und Historie (`5b13896`)
- Aktions-Composables (Refresh, Hinzufügen, Löschen) (`7d2a989`)
- UI-Komponenten (Toolbar, Environment, Tabelle, Chart) + App-Verdrahtung (`3cfee60`)
- Dockerfile, docker-compose (persistenter SQLite-Cache) + Makefile up/down/logs (`73f0909`)
- make dev-up/dev-down (overmind) und Docker-Stack inkl. Dashboard (`89d47ce`)
- API- & Links-Bereich (docs, redoc, openapi, health) (`9fddd50`)
- MangoLila-Dark-Redesign — Header, Statuszeile, Health-Ampel, Tabs (`df5c4ea`)
- Refresh und Delete auch per Symbol (für Papiere ohne ISIN) (`5f6782b`)
- Home-Link, Tab-Icons, Favicon, 8 persistente Themes, Aktionen für alle Zeilen (`854b7bf`)
- Kurs-Historie auch per Symbol (für Papiere ohne ISIN) (`9510ea1`)
- mehr Kontrast, Refresh-Indikator und Historie für ISIN-lose Papiere (`aa74be0`)
- Langfrist-Historie mit echten Tages-Schlusskursen (yfinance-EOD), inkrementell gecacht (`8fd0738`)
- Zeitraum-Umschalter + echte Zeitachse (Tagesverlauf vs. Schlusskurse) (`e605fa6`)
- Börsen-Legende-Tab, Tab 'Assets', deep-linkbare Hash-Routen (`8f9a784`)
- Profil-Links pro Asset (extraETF ETF/Stock, Yahoo), .env-konfigurierbar (`a414cf7`)
- ISIN nachträglich erfassen (manuell) für Assets ohne ISIN (`636abcd`)
- JSON-Abfrage pro Asset im Popup (URL + JSON kopierbar) (`afda1b0`)
- GitHub-Repo und Issues im 'API & Links'-Tab verlinken (`749d917`)
- eigenes StockInfo-Logo (Header + Favicon) und 'powered by MangoLila'-Link (`5bcceea`)
- Volatilität und Thesaurierend/Ausschüttend erfassen (`3675111`)
- Dashboard als statische Dateien ausliefern (konditionaler Mount) (`ca7f90e`)
- relative API-URLs + vite-Dev-Proxy für lokalen Dev-Flow (`68b9648`)
- vereinheitlichtes Multi-Stage-Image (Backend serviert Dashboard) (`9e4b4de`)
- build.sh (Build/Push nach Ökosystem-Konvention) (`0243e21`)

### Fixes

- GITHUB\_OWNER für GHCR-Image-Referenz lowercasen (`114bcf5`)
- docs-Links im Dev proxien + README-Dev-Anleitung korrigieren (`044b1ec`)

### Other changes

- effizienter Instrument-Count für /refresh und sauberer Test-Output (`bc70077`)

### Documentation

- Spec für Vue-Dashboard (DB/Environment-Visualisierung, Refresh, History-Graph) (`e6628b6`)
- detaillierter Umsetzungsplan (Backend-Endpoints + Vue-Frontend, TDD) (`7aa644b`)
- allgemein verständliches README hinzugefügt (`fc4e8a6`)
- Dashboard-URL in make hints ergänzen (`da30fb2`)
- hints klarer — Backend/Dashboard getrennt, http-Hinweis, Dashboard-Startbefehl (`ba4bae2`)
- README auf aktuellen Funktionsstand aktualisiert (`c1c81b3`)
- Spec für Single-Container-Deployment + build.sh (`31103ad`)
- Umsetzungsplan für Single-Container-Deployment (`a224237`)
