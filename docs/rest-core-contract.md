# Der REST-Core von StockInfo — was zugesagt ist

**Vertragsversion 6.2.0** · Stand 2026-12-28

`GET /fields` liefert den Feldvertrag und das aktuelle Detailschema.
`GET /instrument-types` liefert die Typen der konfigurierten Plugins.
Instrumente werden über `identity` beschrieben und über `listing_id`
dauerhaft referenziert. Bekannte Vertragsabweichungen stehen unten.

Die maschinenlesbaren Zusagen stehen in
[`contract/core-contract.json`](../contract/core-contract.json).
Tests halten die laufende App gegen dieses Artefakt.

## Übersicht

- [Warum es das gibt](#warum-es-das-gibt)
- [Börsenentscheidung bei der Aufnahme](#börsenentscheidung-bei-der-aufnahme)
- [Was der Core umfasst](#was-der-core-umfasst)
- [Die Begriffe, die sich sonst niemand erschließt](#die-begriffe-die-sich-sonst-niemand-erschließt)
- [Frühere Wechselkurse](#frühere-wechselkurse)
- [Identität: `listing_id` für Maschinen, `symbol` für Menschen](#identität-listing_id-für-maschinen-symbol-für-menschen)
- [Fehlerantworten: Kennung statt Satz](#fehlerantworten-kennung-statt-satz)
- [Die Generation: woran ein Konsument einen Datensatzwechsel erkennt](#die-generation-woran-ein-konsument-einen-datensatzwechsel-erkennt)
- [Was additiv ist und was ein Bruch wäre](#was-additiv-ist-und-was-ein-bruch-wäre)
- [Der `details`-Container](#der-details-container)
- [Der Vertrag ist abfragbar, nicht nur dokumentiert](#der-vertrag-ist-abfragbar-nicht-nur-dokumentiert)
- [Asset-Typen aus der Plugin-Konfiguration](#asset-typen-aus-der-plugin-konfiguration)
- [Testinstanz für Konsumenten](#testinstanz-für-konsumenten)
- [Wie man den Vertrag prüft](#wie-man-den-vertrag-prüft)

## Warum es das gibt

StockInfo und sein Konsument StockPortfolio haben getrennte Releases.
Der Vertrag beschreibt die gemeinsamen Datenformen und macht Änderungen
zwischen diesen Anwendungen prüfbar.

[↑ Übersicht](#übersicht)

## Börsenentscheidung bei der Aufnahme

`POST /instruments/intake` nimmt eine `identifier` entgegen. Mit
`check_exchange: true` prüft der Core ein neues Listing vor dem Speichern
gegen die konfigurierte bevorzugte Börse. Weicht der MIC ab, liefert er
`202` mit `status: confirmation_required`, `identity`, `name`, `exchange`,
`currency` und `preferred` (`mic`, `name`, `currency`). Die tatsächliche
Währung stammt aus dem Kurs; die bevorzugte Währung aus dem Börsenkatalog.
Zu diesem Zeitpunkt ist das Instrument noch nicht gespeichert.

Das Dashboard erklärt den Vergleich nach Submit als Fließtext und hebt die
ursprüngliche Eingabe, beide Börsennamen und die Kurswährung fett hervor.
Die Alternative steht nach einer Leerzeile. Du entscheidest mit „Übernehmen“
oder „Abbrechen“. Abbruch benötigt keinen weiteren Request. Bestätigung sendet
dieselbe Eingabe mit `check_exchange: true` und der angezeigten `identity`
als `confirmed_listing`. Eine geänderte Auflösung erfordert eine neue
Bestätigung, solange ihre Börse weiterhin von der bevorzugten abweicht. Erfolgreiche Aufnahme liefert `201`, ein vorhandenes Listing
`200`, jeweils mit `InstrumentSummary`.

Gleiche Börse, Paare, reine ISIN-Instrumente und vorhandene Listings benötigen
keine Rückfrage. Eine unbekannte Präferenz erzeugt keinen geratenen Vergleich.
Ohne `check_exchange` wird direkt aufgenommen. Nach einer bestätigten Aufnahme
gibt es keine dauerhafte Warnung und keine Rückfrage beim Lesen oder Refresh.
Die Anfragefelder und die 202-Antwort gehören zu Core-Version `4.3.0`.

[↑ Übersicht](#übersicht)

## Was der Core umfasst

Sechs öffentliche Modelle, jedes mit eigener Pflichtfeldmenge:

| Modell | Endpunkte |
|---|---|
| `quote` | `/quote`, `/quote/{isin}` |
| `instrument` | `/instruments`, `POST /instruments/intake` |
| `daily` | `/quote/{isin}/daily`, `/quote/by-symbol/{symbol}/daily` |
| `history` | `/quote/{isin}/history`, `/quote/by-symbol/{symbol}/history` |
| `fx` | `/fx` |
| `fx_history` | `/fx/history` |

`GET /fields` und `GET /instrument-types` sind ebenfalls im Artefakt und im
OpenAPI-Schnappschuss erfasst. Diagnoseendpunkte (`/env`, `/analyze`, `/ready`),
`/exchanges` und die übrigen Schreibwege des Dashboards gehören nicht zu
diesem versionierten Core.

`POST /instruments/intake` ist der Aufnahmeweg des Dashboards. Der Core
klassifiziert und löst die Eingabe auf; ein Konsument braucht dafür keine
eigene Erkennungslogik. Auch eine Kursabfrage kann ein Instrument speichern.
Eine Eingabe, die wie eine ISIN aussieht, aber nicht die Form einer ISIN
hat (etwa `DE000110253X`: Buchstabe statt Prüfziffer am Ende), lehnt der
Core mit `400` und `code: invalid_isin_format` ab. Sie wird nicht als
Symbol ohne Börsenzusatz behandelt. Die Prüfziffer selbst wird dabei nicht
nachgerechnet: Eine ISIN mit richtiger Form und falscher Prüfziffer (etwa
`DE0001102532`) geht an die Quellen und kommt als `400` mit
`code: instrument_not_found` zurück.

[↑ Übersicht](#übersicht)

## Die Begriffe, die sich sonst niemand erschließt

**`quote_time` gegen `fetched_at`.** Das erste ist der Zeitpunkt, zu dem der
Kurs an der Börse galt; das zweite, wann StockInfo ihn geholt hat. Ein am
Montagmorgen frisch beschaffter Kurs vom Freitagabend hat ein junges
`fetched_at` und ein altes `quote_time`. Wer Aktualität anzeigen will, braucht
beide. Bei `/fx` gilt dasselbe: `quote_time` ist der Stand, den die Quelle
nennt, etwa `as_of` in der YAML-Datei. Yahoo nennt für Devisen keinen
Zeitpunkt; dort ist `quote_time` der Abruf.

**`cached` gegen `stale`.** `cached` heißt nur: Diese Antwort kam ohne
Anbieteraufruf zustande. Über die Güte sagt das nichts — ein Kurs von vor zehn
Minuten ist gut. `stale` heißt: Die frische Beschaffung ist **fehlgeschlagen**,
und der zuletzt bekannte Wert wird trotzdem ausgeliefert, älter als die TTL.
`stale=true` zieht `cached=true` nach sich, umgekehrt gilt es nicht.

**Bekannte Abweichung bei Tageskursen:** Das Vertragsartefakt beschreibt
`daily.close` als unbereinigt. Die Yahoo-Anbindung ruft jedoch
`history(..., auto_adjust=True)` auf und liefert um Dividenden und Splits
bereinigte Kurse. Der Daily-Adapter reicht diese Werte weiter; die REST-Antwort
enthält kein `adjusted`-Feld. Konsumenten dürfen daher derzeit keine
durchgehend unbereinigte Reihe voraussetzen.

**Dividenden in einer Indexreihe.** StockInfo liefert den Indexstand so, wie die
Quelle ihn veröffentlicht. Ob er Dividenden enthält, hängt an der Variante des
Index:

| Index | Dividenden |
|---|---|
| `^990100-USD-STRD`, `^892400-USD-STRD` (MSCI World, MSCI ACWI) | nicht enthalten, Kursindex in USD |
| `^GDAXI` (DAX) | enthalten, Performance-Index in EUR |

Ein Vergleich mit einem ETF ist deshalb nicht ohne Weiteres fair: Dessen
Tageskurse sind bei Yahoo um Ausschüttungen bereinigt, der MSCI-Kursindex
nicht. Die Antwort trägt dafür kein eigenes Feld.

**Alter einer Tagesreihe.** Das `date` des letzten Punktes sagt, wie weit die
Reihe reicht. Liegt es mehrere Handelstage zurück, ist sie veraltet. StockInfo
ergänzt fehlende Tage bei der Abfrage der Tagesreihe.

**Währung ist Pflicht, nicht Zierde.** Ein Preis ohne Währung ist für eine
Depotrechnung wertlos, und die naheliegende Vermutung — „wird schon Euro sein" —
ist bei einem Londoner Listing in Pence falsch. Liefert eine Quelle einen Preis
ohne Währung, kann diese Antwort nicht als Kurs verwendet werden. Liefert
auch keine weitere Quelle einen gültigen Kurs und gibt es keinen nutzbaren
Cachewert, antwortet die API mit `502`.

**Bekannte Abweichung bei Pence-Kursen:** Das REST-Artefakt erlaubt `GBp`
(Pence), der Plugin-Vertrag verlangt dagegen ISO-Währungscodes und lehnt
Untereinheiten ab. Die Yahoo-Kursquelle reicht einen solchen Wert nicht als
gültigen Treffer weiter und rechnet ihn derzeit auch nicht in `GBP` um.
Ein in Pence notiertes Instrument kann deshalb auf eine andere Quelle oder
den Cache zurückfallen; ohne beides schlägt der Abruf fehl.

[↑ Übersicht](#übersicht)

## Frühere Wechselkurse

`GET /fx/history?base=USD&quote=EUR` liefert die Kurse eines Währungspaars aus
der Vergangenheit, in derselben Richtung wie `/fx`: 1 `base` = `rate` `quote`.
Damit rechnet ein Konsument eine lange Kursreihe in seine Währung um.

| Parameter | Bedeutung |
|---|---|
| `interval` | `month` (Vorgabe): der letzte Kurs jedes Monats · `day`: alle Kurse |
| `from`, `to` | Zeitfenster als Datum, beide einschließlich; ohne Angabe die ganze Reihe |

```json
{
  "base": "USD", "quote": "EUR", "interval": "month", "source": "bundesbank",
  "first_date": "1948-06-21", "last_date": "2026-12-28",
  "segments": [
    {"first_date": "1948-06-21", "last_date": "1998-12-30", "origin": "bundesbank", "substitute_currency": "DEM"},
    {"first_date": "1999-01-04", "last_date": "2026-12-28", "origin": "ecb", "substitute_currency": null}
  ],
  "points": [{"date": "1998-12-30", "rate": 0.8553913}, {"date": "1999-01-29", "rate": 0.8784259}],
  "missing_months": [],
  "cached": false, "stale": false, "fetched_at": "2026-12-28T18:40:00+00:00"
}
```

(`points` und die Nachkommastellen sind gekürzt.)

**Reichweite.** `first_date`, `last_date` und `segments` beschreiben die ganze
Reihe, auch wenn das Fenster kleiner ist. Ein Fenster außerhalb davon ergibt
leere `points`.

**Lücken werden nie aufgefüllt.** Tage ohne Kurs fehlen in `points`, etwa
Wochenenden. Monate ganz ohne Kurs stehen in `missing_months`. Bei JPY/EUR
sind das Oktober bis Dezember 1971.

**Der letzte Punkt kann mitten im Monat liegen.** `date` nennt den Tag des
Kurses. Im laufenden Monat ist das der jüngste Kurs, noch nicht der letzte.

**Vor 1999 steht die D-Mark für den Euro.** Den Euro gibt es seit dem
1. Januar 1999. Die Quelle `bundesbank` rechnet davor mit der Notiz der
Frankfurter Börse in D-Mark und dem Festkurs 1 EUR = 1,95583 DEM. Solche
Abschnitte tragen `substitute_currency: "DEM"`.

Eine Rechnung über diesen Abschnitt zeigt, was ein Anleger mit D-Mark erlebt
hätte. Für Anleger aus anderen Euroländern lief es anders, deshalb gehört ein
Hinweis dazu. Ein Paar ohne Euro wie USD/CHF ist auch vor 1999 ein echter Kurs;
`substitute_currency` ist dort `null`.

**Woher die Kurse stammen.** `source` ist die Quelle aus `sources.yaml`,
`origin` die Stelle, die den Kurs festgestellt hat (oder `null`). Die Quelle
`bundesbank` liefert Tageskurse, keine Monatsmittel. Ab 1999 sind es die
Referenzkurse der EZB.

**Wie weit eine Reihe reicht, hängt am Paar.** USD/EUR beginnt im Juni 1948,
CHF/EUR und GBP/EUR im Dezember 1949, JPY/EUR im Dezember 1969. Währungen ohne
Frankfurter Notiz beginnen 1999. Stellt die EZB einen Kurs ein, endet die
Reihe: RUB/EUR am 1. März 2022.

StockInfo speichert eine geladene Reihe und lädt sie frühestens nach 12 Stunden
neu. Fällt die Quelle aus, kommt der gespeicherte Stand mit `stale: true`.

**Fehler** sind dieselben wie bei `/fx`, dazu `time_range_reversed` für ein
verdrehtes Fenster. `fx_pair_not_found` heißt hier: Keine Quelle hat eine Reihe.
Das gilt auch für zwei gleiche Währungen und wenn in `fx:` keine Quelle mit
früheren Kursen steht ([Auswählen](plugins.md#auswählen-sourcesyaml)).

[↑ Übersicht](#übersicht)

<a id="identität-listing_id-für-maschinen-symbol-für-menschen"></a>

## Identität: `listing_id` für Maschinen, `symbol` für Menschen

`identity` ist ein Pflichtobjekt in Quote- und Instrumentantworten.
`identity.kind` bestimmt seine Felder:

| `kind` | Felder | Beispiel |
|---|---|---|
| `listed` | `ticker`, `mic`, optional `isin` | Aktie oder ETF an einem Handelsplatz |
| `pair` | `base`, `quote_currency` | natives Kryptopaar wie BTC/EUR |
| `isin_only` | `isin` | außerbörsliche Anleihe |
| `index` | `index_symbol` | Index wie der MSCI World |

`mic` ist die eindeutige Handelsplatzkennung nach ISO 10383.
Ticker, MIC und ISIN stehen innerhalb von `identity`, nicht daneben.

**Ein Index ist kein handelbares Papier.** Du erkennst ihn an
`identity.kind == "index"`, gleichbedeutend an `type == "index"`. Er lässt sich
nicht kaufen und gehört nicht in ein Depot, sondern dient als Vergleichswert.
`index_symbol` ist das Kürzel, unter dem die Kursquelle ihn führt, etwa
`^990100-USD-STRD` für den MSCI World und `^892400-USD-STRD` für den MSCI
ACWI. Ein quellenübergreifendes Register für solche Kürzel gibt es nicht.

`symbol` bleibt ein Pflichtfeld für die Anzeige, ist aber **nicht garantiert
eindeutig**. Mehrere Listings können denselben Namen tragen.

- **`listing_id`** — eine opake UUID, bei Anlage einmal erzeugt und **nicht**
  aus `ticker`, `mic`, ISIN oder dem lokalen Schlüssel abgeleitet. Jede Zeile
  bekommt eine, unabhängig von ihrer Identitätsform. Sie überlebt manuelle Zuordnung,
  Metadatenänderungen, Sicherung und Wiederherstellung. Konsumenten zerlegen
  sie nie.
- **`409 Conflict`** bei mehrdeutigem Symbol, mit Kandidatenliste im Rumpf —
  statt still das Falsche zu treffen.

**Ein aktives Listing je ISIN.** `isin TEXT UNIQUE` ist eine Grenze, kein
Zufall: Ein Profil wählt genau ein Listing. Mehrere gleichzeitige Listings
derselben ISIN wären eine eigene Schema- und Konsumenten-Erweiterung.

### Zwei Fälle unter einem `409` — unterschieden wird über `code`

Beide Antworten enthalten `code` und `params`. Die Antwort auf ein
mehrdeutiges Symbol ergänzt `detail` und `candidates`:

| `code` | Bedeutung | Gilt an |
|---|---|---|
| `symbol_ambiguous` | Mehrere Listings tragen diesen Anzeigenamen. Rumpf: `detail`, `code`, `params`, `candidates` — jeder Kandidat mit `listing_id`, `symbol`, `mic`, `exchange`, `isin`. | jedem Endpunkt, der ein `symbol` entgegennimmt — lesend wie verändernd |
| `identity_conflict` | Zwei gewachsene Zeilen beanspruchen dieselbe kanonische Identität — `AAPL/XNAS` ohne ISIN neben `AAPL/XNYS` mit ihr, und dieselbe ISIN wandert nach XNAS. Rumpf: `code`, `params` mit `ticker`, `mic`, `isin` (sofern bekannt). | jedem Endpunkt, der speichert |

**Keiner der beiden ist ein Eingabefehler**, und deshalb ist keiner ein `400`:
Beim mehrdeutigen Symbol reicht der Anzeigename nicht zur Auswahl eines
Listings; beim Identitätskonflikt beanspruchen zwei gespeicherte Zeilen
dieselbe Identität.

`symbol_ambiguous` trägt die Kandidaten mit, weil ein `409` ohne sie eine
Sackgasse wäre — mit ihnen hat der Aufrufer je Kandidat eine `listing_id`, und
die ist eindeutig. **Verändert wird dabei nichts.**

`identity_conflict` sagt, was der Fall ist — er löst ihn nicht. Die
Zusammenführung zweier Zeilen ist eine eigene Datenoperation und findet
nicht nebenbei in einer Kursabfrage statt.

[↑ Übersicht](#übersicht)

## Fehlerantworten: Kennung statt Satz

**Jede fachliche Ablehnung antwortet mit `{code, params}` auf oberster
Ebene.** Fachlich heißt: StockInfo selbst lehnt ab. Einen Satz zum Anzeigen
enthält die Antwort nicht. `code` ist eine stabile Kennung, `params` enthält
die Werte für den Satz als Zeichenketten. Den Satz bildet der Konsument in
seiner Sprache; das Dashboard nimmt ihn aus `errors.reason` bzw.
`migration.reason` in `dashboard/src/i18n/`. Eine unbekannte Kennung zeigt
ein Konsument mit einem allgemeinen Satz an, nicht roh.

```json
{ "code": "quote_unavailable", "params": { "identifier": "IE00B3RBWM25" } }
```

Zwei Antworten sind keine fachliche Ablehnung und haben ihre eigene Form:

- **Request-Validierung von FastAPI:** `422` mit einer `detail`-Liste ohne
  `code` (`HTTPValidationError`), etwa bei `limit=0`. Bei Kurs-, Tageskurs- und
  Historienwegen mit beiden `422`-Formen führt OpenAPI beide auf.
- **Betriebszustand:** Das `503` während eines Umzugs oder Starts trägt die
  Kennung als Zeichenkette in `detail` (`migration_pending`,
  `startup_running`, `startup_failed`).

**Jeder Weg kann mit `403` antworten**, bevor die Anfrage die Route erreicht:

- `host_not_allowed`: Der Hostname in der Adresse ist StockInfo unbekannt. Das
  trifft auch Server, die StockInfo über eine Domain aufrufen. Der Name gehört
  dann in `ALLOWED_HOSTS`; welche Namen ohne Eintrag gehen, steht unter
  [Hostnames](../docker/README.md#hostnames).
- `foreign_origin`: Ein Browser schickt die Anfrage für eine Webseite, die
  nicht in `CORS_ORIGINS` steht. Aufrufe ohne Browser trifft das nicht.

Verlangt die Anfrage `text/html`, kommt statt des JSON-Rumpfs eine lesbare
Seite.

Außerdem behält `symbol_ambiguous` zusätzlich das Feld `detail` mit einem
Satz aus der ersten Fassung des Vertrags; ein Konsument liest `code`.

| Bereich | `code` | `params` |
|---|---|---|
| Eingabeform (`422`; `invalid_isin_format` am Aufnahmeweg `400`) | `invalid_isin_format` · `invalid_symbol_format` · `invalid_timestamp` · `time_range_reversed` | `isin` · `symbol` · `name`, `value` · `from`, `to` |
| Kursquellen | `instrument_not_found` (`404`) · `quote_unavailable` (`502`) · `quote_currency_mismatch` (`502`) · `unsupported_instrument_type` (`400`) | `identifier` · `symbol`, `expected`, `delivered` · `symbol`, `instrument_type` |
| Tageskurse | `daily_series_not_found` (`404`) · `daily_source_unavailable` (`502`) | `identifier` |
| Devisen | `fx_pair_not_found` (`404`) · `fx_source_unavailable` (`502`) · `invalid_currency_code` (`422`) | `base`, `quote` |
| Aufnahme und Symbolform (`400`) | `identifier_empty` · `identifier_unknown_form` · `symbol_without_exchange_suffix` · `unknown_exchange_suffix` · `non_canonical_ticker` · `ambiguous_exchange_suffix` · `exchange_not_covered` | — · `identifier` (Symbolform-Kennungen auf den übrigen Wegen: `symbol`) · `mic` |
| Bestand (Dashboard-Wege) | `instrument_not_stored` (`404`) · `listing_not_found` (`404`) · `isin_taken` (`409`) · `refresh_in_progress` (`409`) · `isin_or_symbol_required` (`422`) | `identifier` · `listing_id` · `isin` · — · — |
| Detailwerte (`422`) | `detail_number_required` · `detail_below_minimum` · `detail_above_maximum` · `detail_boolean_required` · `detail_text_required` · `detail_weights_required` · `detail_currency_code_required` · `detail_currency_required` · `detail_currency_not_allowed` · `detail_not_declared` · `detail_not_editable` | `field`; dazu `minimum`, `maximum` bzw. `max_length` |
| Zugriff (`403`, jeder Weg) | `host_not_allowed` · `foreign_origin` | `host` · `origin`, wenn der Browser ihn nennt |
| Vertrag und Umzug | `contract_unavailable` (`503`) · `migration_not_pending` (`409`) | — |
| Sicherungen | `backup_not_found` (`404`) · `backup_incompatible` (`409`) · `backup_schema_too_new` (`422`) | `name`; dazu `reason` mit der Passungsursache |

`instrument_not_found` und `instrument_not_stored` sind verschiedene
Aussagen: Beim ersten haben die Quellen geantwortet und kennen das Papier
nicht, beim zweiten führt der Bestand es nicht, und keine Quelle wurde
gefragt. Welche Quelle bei `quote_unavailable` ausfiel, steht im
Serverprotokoll (Ereignis `quote_unavailable_reason`), nicht in der Antwort: Der Text
stammt aus Ausnahmen der Quellen und kann enthalten, was ein Anbieter in seine
Meldung schreibt.

Kurs-, Tageskurs-, Historien- und Refresh-Wege nehmen ein Papier, das noch
nicht im Bestand ist, zuerst auf. Sie lehnen es deshalb gleich ab:

- **`400 symbol_without_exchange_suffix`** (nur Wege mit Symbol): Das Symbol
  nennt keinen Handelsplatz, und keine Quelle kann es auflösen.
- **`400 unsupported_instrument_type`:** StockInfo führt die Gattung nicht,
  etwa einen Terminkontrakt.
- **`502 quote_currency_mismatch`:** Die Quelle liefert eine andere Währung als
  das Paar verlangt.

Die beiden `409` `identity_conflict` und `symbol_ambiguous` beschreibt der
Abschnitt darüber.

Dieselbe Form tragen zwei Statusfelder außerhalb des Core:
`restore_error` in `GET /backups` (`backup_*` oder `restore_failed`, jeweils
mit `params.name`) und `provenance_warning` in `GET /sources`
(`provenance_mismatch` mit `params.stamped` und `params.running`). Beide sind
`null`, solange nichts vorliegt. `POST /backups/{name}/restore` meldet den
ausstehenden Neustart nur über `restart_required`.

[↑ Übersicht](#übersicht)

## Die Generation: woran ein Konsument einen Datensatzwechsel erkennt

`GET /fields` liefert `generation_id` aus der Datenbank. Die UUID bleibt
über Neustarts erhalten und wird mit der Datenbank gesichert.
`GET /instrument-types` sendet dieselbe UUID im Header `StockInfo-Generation`
und setzt `Cache-Control: no-store`. Sie ist keine Typkatalogversion und
ändert sich nicht automatisch bei jedem Wechsel der Quellenkonfiguration.

Andere Antworten tragen den Header nicht, und er ist nicht für Browser
anderer Origins freigegeben (`Access-Control-Expose-Headers`).

[↑ Übersicht](#übersicht)

## Was additiv ist und was ein Bruch wäre

| additiv (Minor) | Bruch (Major) |
|---|---|
| ein neues optionales Feld | ein Pflichtfeld entfernen oder umbenennen |
| ein neuer Eintrag in `details` | die Art eines Feldes ändern |
| ein neuer Endpunkt | ein optionales Feld zum Pflichtfeld machen |
| ein neuer Wert in `source` | die Bedeutung eines Feldes ändern |
| ein neuer Wert in `type` | eine neue Form in `identity.kind` |
| ein neues Detailfeld mit neuem `kind` | einen Statuscode für einen bestehenden Fall austauschen |

**Regel für den Konsumenten:** Unbekannte Felder werden ignoriert, nicht als
Fehler behandelt. Nur so bleibt eine additive Erweiterung wirklich additiv.

[↑ Übersicht](#übersicht)

## Der `details`-Container

Quote- und Instrumentantworten liefern Werte, Einheiten, Währungen und
Herkunft; `/fields` liefert die zugehörigen Felddefinitionen. Manuelle Werte
werden mit `PATCH /instruments/by-id/{listing_id}/details` gepflegt.
Die [Detailfeld-Anleitung](plugin-authors.md#open-detail-fields) beschreibt
Quellenvorrang, Validierung und das Entfernen manueller Werte.

Welche Form `value` hat, sagt `kind` der Felddefinition: eine Zahl, ein Text,
ein Wahrheitswert oder bei `weights` eine Liste von Anteilen. Ein Konsument
überspringt Felder, deren `kind` er nicht kennt.

### Länder- und Sektorgewichtung

ETFs tragen in `details` die Felder `countries` und `sectors`:

```json
"countries": {
  "value": [
    {"name": "United States", "percentage": 70.5},
    {"name": "Japan", "percentage": 5.7}
  ],
  "unit": "percent",
  "origin": "provider",
  "source": "justetf",
  "as_of": "2026-10-30"
}
```

- **Nur die größten Anteile**, absteigend sortiert. Was zu 100 Prozent fehlt,
  nennt die Quelle nicht einzeln; es steht nicht in der Liste.
- **`name` ist der Name der Quelle**, bei justETF englisch. Einen Länder- oder
  Sektorcode gibt es nicht.
- **`as_of` ist der Stichtag der Bestände**, nicht der Zeitpunkt des Abrufs.
  Nennt die Quelle keinen Stichtag, steht dort der Abruf.
- **Ohne Angabe ist `value` `null`**, etwa bei ETFs aus den USA.
- **Ein eigener Wert gilt vor der Quelle**, anders als bei den übrigen
  Detailfeldern. Er kommt über denselben `PATCH`, ersetzt die ganze Liste und
  steht dann mit `origin: "manual"` in `value`. `{"value": null}` entfernt ihn;
  danach gilt wieder die Quelle.

[↑ Übersicht](#übersicht)

## Der Vertrag ist abfragbar, nicht nur dokumentiert

Ein Dokument, das niemand zur Laufzeit lesen kann, hilft einem Konsumenten
nicht — er müsste raten, ob seine gecachte Feldliste noch stimmt. `GET /fields`
liefert deshalb dieselbe Auskunft im Betrieb.

`meaning` enthält in `core` und `plugin_contract` eine englische
Feldbeschreibung. Diese Sprache ist fest: `Accept-Language` und die
Dashboard-Sprache ändern sie nicht. Die Texte erläutern den Vertrag;
Programme verwenden die Feldnamen, Typen und Pflichtangaben.

Gekürzter Auszug; `core` und `endpoints` enthalten hier jeweils nur einen Eintrag:

```json
{
  "core_version": "6.2.0",
  "core": { "quote": [ {"name": "price", "kind": "number", "required": true, "meaning": "Latest known price in the trading currency. Never guessed or converted."} ] },
  "endpoints": { "quote": [ {"path": "/quote/{isin}", "method": "GET", "query": []} ] },
  "generation_id": "550e8400-e29b-41d4-a716-446655440000",
  "details_version": 0,
  "details": []
}
```

Der Core kommt aus **derselben Datei**, gegen die die Tests die App prüfen.
Der Plugin-Vertrag wird aus den Plugin-Typen abgeleitet. Detailschema,
`details_version` und `generation_id` stammen aus der Datenbank; das beim
Start aus den konfigurierten Plugins ermittelte Detailschema wird dort gespeichert.

Zwei Nummern, zwei Ebenen: `core_version` folgt SemVer über den geschlossenen
Core, `details_version` zählt Änderungen am Detailschema. Zwischenspeichern
sollte ein Konsument unter `(generation_id, core_version, details_version)`.
Zum Erkennen einer Änderung muss er `/fields` erneut abrufen.

[↑ Übersicht](#übersicht)

## Asset-Typen aus der Plugin-Konfiguration

`GET /instrument-types` liefert die Typkennungen für dynamische Filter.
Grundlage sind `SUPPORTED_TYPES` der geladenen Plugin-Klassen in den laufenden
Ketten `resolvers`, `etf_meta`, `quotes` und `daily`. Nur die jeweilige
Rollenklasse zählt; eine reine FX-Kette liefert keine Asset-Typen.
Der Instrumentenbestand spielt keine Rolle. Es gibt keine feste Ersatzliste.

```json
{
  "instrument_types": ["future-type", "stock"],
  "complete": true,
  "sources": [
    {"name": "catalog-quote", "role": "quotes", "instrument_types": ["future-type", "stock"], "status": "available"}
  ]
}
```

Die Gesamtmenge und die Typen je Quelle sind sortiert und duplikatfrei.
`sources` enthält einen Eintrag je konfigurierter Position, in der oben
genannten Rollenfolge und innerhalb der Rolle in Kettenreihenfolge.
Neue Kennungen sind normale Strings und brauchen keine neue Client-Version.

| Status je Quelle/Rolle | Bedeutung | Beitrag zur Typmenge |
|---|---|---|
| `available` | Deklaration lesbar, lokale Betriebsdiagnose positiv | Deklarierte Typen |
| `unavailable` | Deklaration lesbar, aber Quelle derzeit nicht einsatzbereit | Deklarierte Typen bleiben erhalten |
| `unknown_source` | Konfigurierter Name ist nicht geladen oder wurde entfernt | Kein Beitrag |
| `unsupported_role` | Quelle implementiert die ausgewählte Rolle nicht | Kein Beitrag |
| `invalid_declaration` | Typdeklaration fehlt oder ist ungültig | Kein Beitrag |

`complete` ist nur dann `true`, wenn alle ausgewählten Asset-Rollen lesbare
Deklarationen haben. Eine leere Konfiguration liefert HTTP 200 mit
`instrument_types: []`, `sources: []`, `complete: true`. Fehlende oder ungültige
Deklarationen liefern ebenfalls HTTP 200, aber `complete: false`; vorhandene
gültige Typen bleiben enthalten. Ein Betriebsproblem allein macht den Katalog
nicht unvollständig. Gründe zur Betriebsdiagnose stehen unter `/sources`.

Die Auskunft löst keine Kurs-, Resolver- oder Metadatenabfragen aus.
`available` bestätigt keine Erreichbarkeit eines externen Dienstes und keine
Unterstützung jedes einzelnen Instruments. Änderungen an `sources.yaml` oder
Plugin-Dateien werden nach Neustart sichtbar. Der Endpunkt sendet
`Cache-Control: no-store` und `StockInfo-Generation`; die Generation stammt aus
derselben Datenbank wie `generation_id` von `GET /fields` und ist keine Katalogversion.
Clients laden die Auskunft beim Öffnen ihrer Filter neu. Während einer
gesperrten Migration gilt wie für andere Fachendpunkte der HTTP-503-Riegel.

[↑ Übersicht](#übersicht)

## Testinstanz für Konsumenten

**Ein Konsument startet für seine eigenen Prüfungen ein echtes StockInfo mit
eigenen Testdaten, ohne Netz und mit Wegwerf-Datenbank.** Es antworten die
echten Routen mit echter Validierung, echtem Cache und SQLite. Dafür braucht
der Konsument nur, was hier steht, und keines von StockInfos Modulen.

Zugesagt sind diese Bausteine:

| Baustein | Zusage |
|---|---|
| Startbefehl | `uvicorn app.main:app --app-dir <Checkout>` mit der Python-Umgebung des Checkouts |
| `DATABASE_PATH` | zeigt auf eine Datei im Testordner; dieser Ordner ist das Datenverzeichnis |
| `sources.yaml` | im Testordner, nennt die Quellen je Rolle; Vorlage [`examples/sources-standalone.yaml`](../examples/sources-standalone.yaml) |
| Testdaten | eine Datei im Format der mitgelieferten Dateiquelle `yaml-file`; Vorlage [`examples/assets-standalone.yaml`](../examples/assets-standalone.yaml) |
| eigene Testquelle | optional als `plugins/<name>.py` im Testordner, geschrieben gegen die [Plugin-API](plugins.md) |
| Bereitschaft | `GET /ready` antwortet `200` |

Alles Weitere läuft über die Routen dieses Vertrags.

### Starten

`STOCKINFO` ist der Checkout von StockInfo, `TEST_DIR` ein leerer Ordner, der
nach dem Lauf gelöscht wird:

```bash
cp my-test-assets.yaml "$TEST_DIR/assets.yaml"
sed "s#/data/assets-standalone.yaml#$TEST_DIR/assets.yaml#g" \
  "$STOCKINFO/examples/sources-standalone.yaml" > "$TEST_DIR/sources.yaml"
cd "$TEST_DIR"
DATABASE_PATH="$TEST_DIR/stockinfo.db" "$STOCKINFO/.venv/bin/uvicorn" app.main:app \
  --app-dir "$STOCKINFO" --host 127.0.0.1 --port 8765
```

Der Arbeitsordner ist der Testordner, weil StockInfo seine `.env` aus dem
Arbeitsordner liest (`app/config.py`). Einstellungen aus dem Checkout greifen
so nicht.

### Testdaten

Die Dateiquelle `yaml-file` bedient alle fünf Rollen aus einer Datei: Auflösung,
Kurs (`price`), Tagesreihe (`history`), Metadaten (`ter_bps`, `provider`,
`fund_domicile`, `countries`, `sectors`) und Devisenkurse (`fx_rates`, frühere
Kurse darin unter `history`). Die Vorlage enthält für USD/EUR eine
Beispielreihe mit D-Mark-Abschnitt und einem fehlenden Monat. Die Dateiquelle
kennt die Identitätsformen `listed`, `pair`, `isin_only` und `index` und die
Gattungen `stock`, `etf`, `etc`, `fund`, `crypto`, `bond` und `index`. Das Format beschreiben die
Vorlage und der Kopf von [`plugin_api/examples/yaml_file.py`](../plugin_api/examples/yaml_file.py).

- **Papiere anlegen** wie im Betrieb: `POST /instruments/intake` mit ISIN oder
  Symbol. Danach liefern `/quote/…`, `/quote/…/daily` und die übrigen Routen.
- **Kurs ändern ohne Neustart:** die Datei ändern und
  `POST /refresh/by-symbol/{symbol}` aufrufen. Die Quelle liest eine geänderte
  Datei beim nächsten Abruf neu.

**Grenzen der Dateiquelle.** Ein Symbol und eine ISIN gehören genau einem
Eintrag, dasselbe Symbol an zwei Börsen geht also nicht. Weitere Metadaten
als die genannten kennt sie nicht. Für beides schreibt der Konsument eine
eigene Testquelle als Datei unter `plugins/` im Testordner und nennt ihren
Namen in `sources.yaml`. Sie kann auch eigene Detailfelder deklarieren
([Open detail fields](plugin-authors.md#open-detail-fields)). Die Plugin-API
ist ein eigenes, versioniertes Paket und hängt nicht an StockInfos Innenleben.

### Kein Netz

Ins Netz geht die Testinstanz nur, wenn `sources.yaml` es zulässt:

- **Jede der fünf Rollen nennen** (`resolvers`, `etf_meta`, `quotes`, `daily`,
  `fx`). Für eine fehlende Rolle gilt die Vorgabe mit Online-Quellen. Die
  Vorlage nennt alle fünf.
- **Keine `plugins.packages`** eintragen. StockInfo installiert sie beim Start
  per pip.

### Fehlantworten bleiben beim Konsumenten

StockInfo hat keinen Schalter für künstliche Fehler. Ein solcher Endpunkt
stünde auch im ausgelieferten Image, als Steuerstelle ohne Anmeldung, und
welche Fehler ein Konsument braucht, weiß nur er. Er erzeugt sie zwischen sich
und StockInfo, etwa in dem Proxy, über den er StockInfo ohnehin anspricht.
Fehler, die StockInfo selbst meldet, etwa ein unbekanntes Papier, kommen echt
aus der Testinstanz.

### Was stabil bleibt

Stabil sind die Bausteine aus der Tabelle oben, die Vorlagen in `examples/`
und die Routen dieses Vertrags. StockInfos Module, Klassen und Testordner
gehören nicht dazu; wer sie importiert, bricht beim nächsten Umbau.
`tests/test_consumer_test_instance.py` startet die Testinstanz genau so wie
oben, prüft Kurs, Tagesreihe, Devisen und Details aus der Datei und hält
jeden Netzversuch fest. Eine Änderung an diesen Bausteinen ist eine
Vertragsänderung und steht im [Changelog](../CHANGELOG.md).

[↑ Übersicht](#übersicht)

## Wie man den Vertrag prüft

Ohne Cross-Repo-CI, in drei Stufen:

1. **StockInfo** prüft die App gegen einen OpenAPI-Schnappschuss und die
   Pflichtfelder des Artefakts (`tests/test_contract_openapi.py`). Der Test
   schlägt an, sobald sich ein erfasstes Modell, ein Core-Pfad, `/fields`
   oder `/instrument-types` gegenüber dem gespeicherten Stand ändert.
   `tests/test_consumer_test_instance.py` hält die
   [Testinstanz für Konsumenten](#testinstanz-für-konsumenten).
2. **StockPortfolio** prüft seine Mapper gegen eigene Beispielantworten.
   Was die laufende App liefert, beschreiben `/fields`, `/instrument-types`
   und der OpenAPI-Schnappschuss
   ([`contract/README.md`](../contract/README.md#für-konsumenten)).
3. **Vor Releases** ein kleiner Lauf: eine bestehende Position gegen eine
   frische Profil-Datenbank.

Kein Repo klont das andere.

[↑ Übersicht](#übersicht)
