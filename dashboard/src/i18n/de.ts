/** Deutscher Message-Katalog — Schema-Quelle; direkte Anrede einheitlich mit du/dein. */
/**
 * Die fünf Rollen der Quellenkette — **einmal** benannt.
 *
 * Die Analyse liest sie über `analysis.role`; als eigenes Objekt, damit ein
 * weiterer Leser dieselben Wörter nimmt, statt sie neu zu schreiben.
 */
const roles = {
  resolvers: 'Auflösung',
  quotes: 'Kurs',
  daily: 'Tagesreihe',
  etf_meta: 'Metadaten',
  fx: 'Devisen',
}

export const de = {
  details: {
    loading: 'Lade Felder…',
    editField: '{field} bearbeiten',
    currency: 'Währung',
    shadowed: 'Eigener Wert {value} wird von der Quelle verdeckt.',
    loadFailed: 'Feldkatalog konnte nicht geladen werden.',
    empty: 'Für dieses Instrument sind keine Detailfelder deklariert.',
    amountMillions: '{amount} Mio. {currency}',
  },
  /** Länder- und Sektorgewichtung im Detailbereich. */
  weights: {
    remainder: 'Übrige',
    asOf: 'Stand: {date}',
    ownAsOf: 'Eigener Wert vom {date}',
  },
  /** Sektoren, wie die Quellen sie nennen; Unbekanntes erscheint unverändert. */
  sectors: {
    business_services: 'Unternehmensdienste',
    consumer_cyclicals: 'Zyklischer Konsum',
    consumer_non_cyclicals: 'Nichtzyklischer Konsum',
    consumer_services: 'Verbraucherdienste',
    energy: 'Energie',
    finance: 'Finanzen',
    healthcare: 'Gesundheit',
    industrials: 'Industrie',
    non_corporate: 'Keine Unternehmen',
    non_energy_materials: 'Rohstoffe (ohne Energie)',
    technology: 'Technologie',
    telecommunication: 'Telekommunikation',
    utilities: 'Versorger',
  },
  /*
   * Wortmarke in zwei Teilen: Farbig ist der Teil, der die App
   * unterscheidet — "Stock" teilen sich alle. Getrennt im Katalog und
   * nicht im Template zerschnitten, sonst wandert die Teilung nicht mit
   * dem Namen.
   */
  app: { brandLead: 'Stock', brandAccent: 'Info' },

  /*
   * Was in einer Zelle steht, die keinen Wert hat — **an einer Stelle**. Jede
   * weitere Fassung im Quelltext wäre eine zweite Wahrheit, die niemand
   * mitzieht.
   *
   * Ein Bindestrich, kein Geviertstrich: Der Geviertstrich ist ein
   * Satzzeichen für Gedankenstriche, keine Marke für einen fehlenden Wert.
   */
  common: { noValue: '-', percent: '{value} %', loading: 'Daten werden geladen' },
  // Gattungen des Core (`app/providers/base.py`, INSTRUMENT_TYPES); eine
  // Gattung, die nur ein Plugin kennt, erscheint unverändert. `future` und
  // `option` führt StockInfo nicht, nennt sie aber in der Ablehnung.
  instrumentTypes: {
    stock: 'Aktie',
    etf: 'ETF',
    etc: 'ETC',
    fund: 'Fonds',
    crypto: 'Krypto',
    bond: 'Anleihe',
    index: 'Index',
    future: 'Terminkontrakt',
    option: 'Option',
  },
  // Dieselben Gattungen als Name einer Gruppe in der Übersicht.
  instrumentGroups: {
    stock: 'Aktien',
    etf: 'ETFs',
    etc: 'ETCs',
    fund: 'Fonds',
    crypto: 'Krypto',
    bond: 'Anleihen',
    index: 'Indizes',
  },

  nav: {
    assets: 'Assets',
    exchanges: 'Börsen',
    analysis: 'Analyse',
    fx: 'Devisen',
    home: 'Zur Startseite',
    settings: 'Einstellungen',
  },
  toolbar: {
    placeholder: 'ISIN oder Symbol (z.B. VGWL.DE)',
    add: 'Hinzufügen',
    refreshAll: 'Alle aktualisieren',
    // Der Hinweis neben dem Feld: je Art der Eingabe ein Beispiel.
    inputHint: 'Was kann ich hier eingeben?',
    inputIsin: 'ISIN',
    inputSymbol: 'Symbol mit Börsenkürzel',
    inputPair: 'Kryptopaar',
    inputIndexWorld: 'Index MSCI World',
    inputIndexAcwi: 'Index MSCI ACWI',
  },
  table: {
    title: 'Assets',
    empty: 'Noch keine Wertpapiere gecacht — oben per ISIN oder Symbol hinzufügen.',
    dataNotice: 'Die angezeigten Kurse und Kennzahlen können verzögert, unvollständig oder fehlerhaft sein. Angezeigte Kurse sind keine verbindlichen Handelskurse. Prüfe wichtige Angaben vor einer Entscheidung anhand der ursprünglichen Quelle und deiner Eingaben. StockInfo kann ihre Richtigkeit nicht garantieren; für Gewährleistung und Haftung gelten die gesetzlichen Regeln.',
    colSymbol: 'Symbol',
    toggleDetails: 'Details ein-/ausblenden',
    colIsin: 'ISIN',
    /*
     * Warum in diesen beiden Spalten ein Strich stehen kann — **die** Quelle
     * dafür, für jede Darstellungsform. Der Wortlaut nennt deshalb kein
     * einzelnes Papier: Er steht am Spaltenkopf der Tabelle wie neben dem
     * Strich der Karte.
     */
    noIsinReason:
      'Ein Bindestrich steht, wo es keine ISIN gibt: Währungspaare und Indizes werden über ihr Symbol geführt. Du musst hier nichts nachtragen.',
    noSymbolReason:
      'Ein Bindestrich steht, wo es kein Börsensymbol gibt: Manche Papiere — etwa eine OTC-Anleihe — werden allein über ihre ISIN identifiziert.',
    colName: 'Name',
    colType: 'Typ',
    colPrice: 'Kurs',
    colTer: 'TER',
    colVola: 'Vola 1J',
    colAccumulating: 'Thes.',
    yes: 'Ja',
    no: 'Nein',
    addIsin: 'ISIN nachtragen',
    addIsinShort: '+ ISIN',
    jsonShort: 'JSON',
    extraetfShort: 'eETF',
    yahooShort: 'Y!',
    isinPlaceholder: 'ISIN eintragen',
    isinInvalid: 'ungültige ISIN',
    save: 'Speichern',
    cancel: 'Abbrechen',
    showJson: 'JSON-Abfrage anzeigen',
    extraetfProfile: 'extraETF-Profil',
    yahooFinance: 'Yahoo Finance',
    refresh: 'Aktualisieren',
    remove: 'Löschen',
    more: 'mehr',
    less: 'weniger',
    details: 'Weitere Kennzahlen',
    sortBy: 'Sortieren nach',
    sortNone: 'Ohne Sortierung',
    sortAsc: 'Aufsteigend',
    sortDesc: 'Absteigend',
    groupUntyped: 'Ohne Typ',
    collapseAllGroups: 'Alle Gruppen einklappen',
    expandAllGroups: 'Alle Gruppen ausklappen',
  },
  chart: {
    priceLabel: 'Kurs',
    startLabel: 'Start',
    since: 'seit {date}',
    loading: 'Lade…',
    empty: 'Keine Historie im gewählten Zeitraum.',
    single: 'Im gewählten Zeitraum gibt es erst einen Kurs: {price} ({time}).',
    periodChange: 'Im Zeitraum',
    vsStart: 'ggü. Start',
    canvasLabel: 'Kursverlauf {symbol}, {range}',
    canvasLabelChange: 'Kursverlauf {symbol}, {range}: {change}',
    rangeLabel: 'Zeitraum',
    ranges: {
      oneWeek: '1W',
      oneMonth: '1M',
      threeMonths: '3M',
      oneYear: '1J',
      max: 'Max',
    },
  },
  confirmExchange: {
    title: 'Andere Börse gefunden',
    found: '{identifier} wurde an deiner bevorzugten Börse, {exchange}, nicht gefunden.',
    alternative: 'Als Alternative schlage ich dir die {exchange} in {currency} vor.',
    confirm: 'Übernehmen',
  },
  exchanges: {
    pluginHint: 'Plugins können weitere Handelsplätze und MICs ergänzen. Wie das geht, erklärt die {guide}.',
    pluginGuide: 'Anleitung für Plugin-Autoren',
    title: 'Handelsplätze',
    hint: 'Verwende Ticker und App-Suffix, z. B. {alias}. Alternativ ist der MIC möglich: {mic}.',
    yamlHint: 'Die YAML-Datei liefert nur Kurse für hinterlegte Wertpapiere.',
    colSuffix: 'App-Suffix',
    colExchange: 'Handelsplatz',
    default: 'Standard',
    penceNote: 'London notiert häufig in Pence (1/100 GBP).',
    mic: 'MIC',
    support: 'Kursquelle',
    reload: 'Neu laden',
    search: 'MIC, Handelsplatz oder Quelle suchen',
    empty: 'Keine Handelsplätze gefunden.',
    unspecified: 'Nicht angegeben',
    noSupport: 'Im aktuellen Profil nicht abgedeckt',
    unspecifiedHint: 'Für diese Kursquellen ist die Börsenabdeckung unbekannt.',
    yamlRefreshInfo: 'Wenn du in der YAML-Datei Kurse für weitere Handelsplätze einträgst, klicke auf „Neu laden“. Danach erscheinen die zusätzlich abgedeckten MICs. Im reinen YAML-Profil gibt es keine Online-Abfrage.',
    sourceInfo: 'Über die Kursquellen',
    marketInfo: 'Die Quelle bietet Kurse für die zugeordneten Handelsplätze an. Für einzelne Wertpapiere können Kurse fehlen.',
    inventoryInfo: 'Die Quelle liefert ausschließlich hinterlegte Kurse oder den jüngsten gepflegten Schlusskurs. Das bedeutet keine allgemeine Abdeckung der Börse.',
    showUnavailable: 'Nicht abgedeckte Börsen anzeigen',
    regions: {
      germany: 'Deutschland',
      usa: 'USA',
      europe: 'Europa',
      global: 'Global',
    },
    yamlFile: 'YAML-Datei',
  },
  env: {
    title: 'Environment',
    refreshNote:
      'Automatischer Kurs-Update: Ein Hintergrund-Scheduler aktualisiert die Kurse aller ' +
      'gecachten Instrumente beim Start und danach alle {minutes} Minuten (Refresh-Intervall, ' +
      'per Setting änderbar). ' +
      'Unabhängig davon gilt bei jeder Abfrage die Cache-TTL — ist ein Kurs älter, wird er ' +
      'direkt frisch von der Quelle geholt.',
    version: 'Version',
    dbPath: 'DB-Pfad',
    cacheTtl: 'Cache-TTL (h)',
    refreshInterval: 'Refresh-Intervall (min)',
    metadataTtl: 'Metadaten-TTL (d)',
    defaultExchange: 'Default-Börse',
    strictExchange: 'Strikte Börse',
    strictExchangeHint:
      'Aktiv (ja): Kurse werden nur an der Default-Börse abgefragt — findet die ' +
      'Auflösung dort nichts, gibt es einen Fehler (404) statt Ausweichen auf eine ' +
      'andere Börse.',
    hostPort: 'Host:Port',
    openfigiKeySet: 'OpenFIGI-Key gesetzt',
    yes: 'ja',
    no: 'nein',
    sourceNote:
      'Diese Werte stammen aus Umgebungsvariablen bzw. der .env-Datei (im ' +
      'Docker-Container: Container-Environment) und werden beim Start gelesen. ' +
      'Vorlage aller Schlüssel: {example}.',
  },
  analysis: {
    title: 'Live-Analyse',
    /*
     * **„Externe Abfragen" stand hier zu Unrecht.** Gemessen wird die
     * konfigurierte Kette — in einem reinen Dateiprofil verlässt dabei nichts
     * den Rechner. Der Cache bleibt außen vor, das gilt weiter.
     */
    hint: 'Misst die konfigurierte Quellenkette Rolle für Rolle — am Cache vorbei.',
    pickInstrument: 'Instrument wählen',
    orEnter: 'oder ISIN/Symbol eingeben',
    placeholder: 'ISIN oder Symbol (z.B. EUNL.DE)',
    run: 'Analysieren',
    running: 'Messe…',
    rows: 'keine Zeilen | 1 Zeile | {count} Zeilen',
    unsupported: 'Gattung {type} wird nicht geführt',
    failed: 'Bei „Fehler“ konnte die Quelle nicht antworten. Das Serverprotokoll nennt den Grund.',
    unusable: 'Diese Quellen sind eingetragen, arbeiten aber nicht',
    /*
     * **Rolle statt Anbietername.** Die Analyse misst, was die konfigurierte
     * Kette tut; welche Quelle in einer Rolle steht, entscheidet
     * `sources.yaml`. Ihr Name bleibt roh — er soll in der Datei
     * wiederzufinden sein.
     */
    colRole: 'Rolle',
    colSource: 'Quelle',
    role: roles,
    status: {
      ok: 'geliefert',
      empty: 'nichts',
      error: 'Fehler',
      /* Nicht „übersprungen": Die Kaskade hatte schon eine Antwort. */
      skipped: 'nicht gefragt',
    },
    colSeconds: 'Dauer',
    colStatus: 'Status',
    total: 'Gesamt',
    seconds: '{value} s',
    empty: 'Noch keine Messung — Instrument wählen und „Analysieren" klicken.',
  },
  fx: {
    title: 'Devisen',
    hint: 'Wechselkurs 1 Basis = x Ziel. Beispiel: EUR→USD ≈ 1,15.',
    amount: 'Betrag',
    base: 'Basiswährung', quote: 'Zielwährung', swap: 'Tauschen',
    convert: 'Umrechnen', converting: 'Hole…',
    quoteTime: 'Kurszeit', source: 'Quelle', status: 'Status',
    fresh: 'aktuell', stale: 'veraltet',
  },
  links: {
    title: 'API & Links',
    base: 'Basis:',
    swagger: 'Swagger-UI (/docs)',
    openapi: 'OpenAPI (JSON)',
    health: 'Health',
    project: 'Projekt',
    repo: 'GitHub-Repo',
    issues: 'Issues',
  },
  themes: {
    title: 'Theme',
    hint: 'Auswahl wird gespeichert und beim nächsten Start wiederhergestellt.',
    active: 'aktiv',
    /*
     * Die Kennungen kommen aus dem Fundament; hier stehen nur die
     * Worte. Fehlt eines, zeigt die Kachel die Kennung — besser als
     * eine leere Beschriftung.
     */
    names: {
      mangolila: 'MangoLila',
      amber: 'Bernstein',
      petrol: 'Petrol',
      classic: 'Klassisch',
      macos: 'macOS',
      slate: 'Schiefer',
      ocean: 'Ozean',
      forest: 'Wald',
      aurora: 'Aurora',
      carbon: 'Karbon',
      paper: 'Papier',
      sepia: 'Sepia',
      meadow: 'Wiese',
      mono: 'Mono',
    },
  },
  language: {
    title: 'Sprache',
    de: 'Deutsch',
    en: 'Englisch',
  },
  backups: {
    title: 'Backups der Datenbank',
    sizeKb: '{value} kB',
    hint:
      'Es bleiben {keep} Backups liegen; das älteste weicht beim Anlegen ' +
      'des nächsten. Backups werden auf Knopfdruck erstellt, nicht nach Zeitplan.',
    create: 'Backup erstellen',
    restore: 'Wiederherstellen',
    empty: 'Noch kein Backup angelegt.',
    colCreated: 'Zeitpunkt',
    colSize: 'Größe',
    colFit: 'Passung',
    fits: 'passt zur laufenden Quellenlage',
    reason: {
      /* Die Kennungen aus `BackupReason.code`; den Satz bildet das UI. */
      backup_schema_too_new: 'Schema {version} ist neuer als diese App ({app})',
      backup_fingerprint_mismatch: 'Manifest und Datenbank nennen verschiedene Kennungen',
      backup_data_version_differ: 'Inkompatible Plugin-Datenversion',
      line: '{field}: dort {theirs}, hier {ours}',
      none: '—',
    },
    /*
     * **Der Neustart steht vor der Entscheidung.** Ihn erst in der Antwort zu
     * nennen hieße, ihn mitzuteilen, nachdem der Benutzer geklickt hat.
     */
    confirmTitle: 'Wiederherstellen?',
    confirmBody: '{name} wird beim nächsten Start eingespielt.',
    confirmRestart:
      'Dafür ist ein Neustart der App nötig. Bis dahin läuft der bisherige ' +
      'Bestand unverändert weiter.',
    confirmYes: 'Vormerken',
    confirmNo: 'Abbrechen',
    forceLabel: 'Trotzdem einspielen — {reason}',
    pending: 'Ein Neustart steht aus: {name} wird beim nächsten Start eingespielt.',
    /* {reason} ist ein ganzer Satz aus `errors.reason` (T-148). */
    failed: 'Das Einspielen ist gescheitert. {reason} Es wird nicht erneut versucht.',
  },
  settings: {
    sectionLabel: 'Einstellungsbereich',
    tab: {
      appearance: 'Darstellung',
      language: 'Sprache',
      links: 'API & Links',
      backups: 'Backup',
      environment: 'Environment',
      about: 'About',
    },
    language: {
      hint:
        'Ohne eigene Wahl folgt die Sprache dem Browser. Eine Auswahl hier wird ' +
        'gespeichert und beim nächsten Start wiederhergestellt.',
    },
  },
  status: {
    poweredBy: 'powered by',
    about: 'Über StockInfo',
    version: 'v{version}',
    instruments: 'keine Papiere | ein Papier | {count} Papiere',
    /*
     * Wer für Kurse gefragt wird, in Rangfolge. **„Kurse", nicht „Quelle":**
     * Die Zeile nennt eine von fünf Rollen; die übrigen vier kann jemand
     * anderes bedienen.
     */
    quoteChain: 'Kurse: {chain}',
    online: 'Online',
    checking: 'Prüfe…',
    offline: 'Offline',
  },
  outage: {
    title: 'StockInfo antwortet nicht',
    text: 'Kurse und Änderungen kommen gerade nicht an. Sobald StockInfo wieder antwortet, lädt die Übersicht von selbst neu.',
    recheck: 'Erneut prüfen',
  },
  about: {
    title: 'Über StockInfo',
    providerName: 'MangoLila GmbH',
    providerStreet: 'Dorfstraße 112',
    providerCity: '6363 Westendorf',
    providerCountry: 'Österreich',
    websiteLink: 'www.mangolila.at',
    intro: 'StockInfo zeigt Kurse und Kennzahlen aus externen Quellen und aus deinen Eingaben.',
    data: 'Angaben können fehlen, veraltet oder fehlerhaft sein. Angezeigte Kurse sind keine verbindlichen Handelskurse.',
    use: 'Prüfe wichtige Angaben vor einer Entscheidung bei der ursprünglichen Quelle. StockInfo berücksichtigt deine persönliche Situation nicht und bietet keine persönliche Anlageberatung.',
    legal: 'Die Software steht unter der GNU AGPL 3.0. Du darfst sie nutzen, ändern und weitergeben. MangoLilas Erklärung für Verbraucher erläutert die geltenden Regeln zu Gewährleistung und Haftung.',
    licenseLink: 'GNU AGPL 3.0 (Englisch)',
    sourceLink: 'Quellcode dieser Version',
    licensingLink: 'Lizenz- und Verbrauchererklärung',
    financialContentLink: 'MangoLila: Hinweise zu Finanzinhalten',
  },
  json: {
    title: 'JSON — {symbol}',
    copyUrl: 'URL kopieren',
    copyJson: 'JSON kopieren',
    loading: 'Lade…',
  },
  copy: {
    label: '{text} kopieren',
    done: 'kopiert ✓',
    failed: 'Kopieren hat nicht geklappt. Markiere den Text und kopiere ihn von Hand.',
  },
  indexHelp: {
    title: 'Hilfe: Indizes',
    intro:
      'Ein Index wie der MSCI World lässt sich als Vergleichswert aufnehmen. ' +
      'Kopiere hier sein Kürzel und füge es unter {assets} ins Eingabefeld ein.',
    listTitle: 'Indizes mit langer Kursreihe',
    listText: 'Mit diesen Indizes kannst du über längere Zeit vergleichen.',
    groups: { msci: 'MSCI', america: 'USA', europe: 'Europa', asia: 'Asien' },
    build: 'Anderes MSCI-Kürzel zusammenstellen',
    buildText: 'Für die meisten Kombinationen gibt es nur den aktuellen Kurs. Die mit langer Kursreihe stehen schon oben.',
    index: 'Index',
    ownNumber: 'Eigene MSCI-Nummer',
    ownNumberPlaceholder: 'Nummer, z.B. 990100',
    numberMissing: 'Gib zuerst die Nummer des Index ein.',
    currency: 'Währung',
    variant: 'Variante',
    variants: {
      STRD: { name: 'Kurs', text: 'Reiner Kursindex, ohne Dividenden' },
      NETR: { name: 'Netto', text: 'Dividenden nach Abzug von Quellensteuer wieder angelegt' },
      GRTR: { name: 'Brutto', text: 'Dividenden ohne Steuerabzug wieder angelegt' },
    },
    result: 'Dein Kürzel',
    status: {
      series: 'Lange Kursreihe ab {date}.',
      quote: 'Nur der aktuelle Kurs, keine Kurse aus der Vergangenheit. Für einen Vergleich über längere Zeit reicht das nicht.',
      none: 'Diese Kombination liefert keinen Kurs und lässt sich nicht aufnehmen.',
      unknown: 'Nicht geprüft. Ob es zu dieser Nummer Kurse gibt, zeigt sich erst beim Hinzufügen.',
    },
    seriesFor: 'Lange Kursreihe gibt es für:',
    noSeries: 'Eine lange Kursreihe gibt es für diesen Index in keiner Kombination.',
    parts: {
      caret: 'Kennzeichen für einen Index, gehört immer dazu',
      number: 'Nummer, unter der MSCI den Index {name} führt',
      ownNumber: 'Deine MSCI-Nummer',
      currency: 'Währung, in der der Index berechnet ist',
    },
    numbersTitle: 'Wo steht die Nummer eines MSCI-Index?',
    numbersText:
      'In der Adresse seiner Seite bei MSCI. Öffne zum Beispiel {link}: ' +
      'In der Adresszeile steht {number}. Wähle dann oben „Eigene MSCI-Nummer“.',
    since: '{currency} · Kurse ab {year}',
    withDividends: 'mit Dividenden',
    checked:
      'Geprüft am {date} mit den mitgelieferten Online-Quellen. ' +
      'Die Anbieter können ihr Angebot jederzeit ändern.',
  },
  toast: {
    // Name des ✕ für Vorleseprogramme; Naive UI sagt sonst fest „close“.
    close: 'Meldung schließen',
  },
  errors: {
    // Überschrift des Fehler-Toasts; der Text darunter ist die Meldung selbst.
    title: 'Fehler',
    /*
     * Zähler im Toast. Heute unsichtbar — die Anzeigedauer steht fest auf 0,
     * Fehler bleiben also stehen. Der Eintrag steht trotzdem hier, weil das
     * Fundament die Beschriftung verlangt statt sie fest zu verdrahten: Es hat
     * keinen Katalog, und ein deutsches Wort darin wäre in `en` sofort falsch.
     */
    closesIn: 'schließt in {n} s',
    instruments: 'Instrumente konnten nicht geladen werden',
    environment: 'Environment konnte nicht geladen werden',
    exchanges: 'Börsen konnten nicht geladen werden',
    daily: 'Tageshistorie konnte nicht geladen werden',
    refresh: 'Refresh fehlgeschlagen',
    rawQuote: 'Abfrage fehlgeschlagen',
    addIdentifier: 'Hinzufügen von „{identifier}“ fehlgeschlagen',
    refreshOne: 'Aktualisieren fehlgeschlagen',
    remove: 'Löschen fehlgeschlagen',
    setIsin: 'ISIN konnte nicht gespeichert werden',
    analysis: 'Analyse fehlgeschlagen',
    fx: 'Wechselkurs konnte nicht geladen werden',
    overrides: 'Kennzahlen konnten nicht gespeichert werden',
    backupsLoad: 'Backups konnten nicht geladen werden',
    backupCreate: 'Backup fehlgeschlagen',
    backupRestore: 'Wiederherstellen fehlgeschlagen',

    /*
     * Der **Grund** hinter der Kategorie darüber, je Kennung aus
     * `ErrorDetail.code`. Das Backend schickt die Kennung und ihre Werte, den
     * Satz bildet das UI — so steht es in `app/models.py` zugesagt.
     *
     * Bis T-35 gab es diesen Katalog nicht: Jeder Fehlschlag zeigte nur seine
     * Kategorie, der Grund stand in der Browserkonsole. Eine unauflösbare ISIN
     * war damit von einem Netzausfall nicht zu unterscheiden.
     */
    reason: {
      /*
       * **Kein Text nennt eine Quelle beim Namen.** Welche Quellen antworten,
       * entscheidet `sources.yaml`; mit einem CSV-Profil oder einem fremden
       * Plugin wäre „über OpenFIGI und Yahoo" schlicht gelogen. Die
       * Oberfläche weiß es nicht und behauptet es deshalb nicht — wer wissen
       * will, wer gefragt wurde, findet es in `GET /sources`.
       */
      instrument_not_found:
        'Zu {identifier} hat keine der eingerichteten Quellen ein Wertpapier ' +
        'gefunden.',
      unsupported_instrument_type:
        '{symbol} hat die Gattung {instrument_type}. Diese nimmt StockInfo ' +
        'derzeit nicht auf.',
      quote_currency_mismatch:
        '{symbol} notiert in {expected}, die Quelle lieferte {delivered} — ' +
        'das ist ein anderes Instrument.',
      identifier_empty: 'Es wurde nichts eingegeben.',
      exchange_not_covered: 'Für {mic} ist im aktuellen Profil keine Kursquelle verfügbar. Die verfügbaren Handelsplätze findest du unter „Börsen“.',
      identifier_unknown_form:
        '{identifier} ist weder eine ISIN noch ein Symbol mit Börsenkürzel.',
      /*
       * **Und keiner behauptet mehr, als er weiß.** Hier stand „Das Papier
       * gibt es — nur konnte gerade niemand nachsehen." Das ist genau die
       * Aussage, die `Unavailable` **nicht** trägt: Wenn keine Quelle
       * geantwortet hat, ist offen, ob es das Papier gibt. Der Unterschied zu
       * `instrument_not_found` ist der ganze Sinn der beiden Kennungen.
       */
      quote_unavailable:
        'Keine Quelle konnte nachsehen: {identifier}. Ob es das Papier gibt, ' +
        'ist damit offen.',
      /*
       * **Dieselbe Trennung eine Ebene tiefer.** Die vier Kennungen darunter
       * kommen paarweise: Einmal hat die Kette vollständig geantwortet und
       * nichts gefunden, einmal war sie gestört. Wer beides gleich benennt,
       * schickt den Betreiber zur Fehlersuche bei einer Quelle, die gar nichts
       * falsch gemacht hat.
       */
      daily_series_not_found:
        'Für {identifier} führt keine der eingerichteten Quellen eine ' +
        'Kurshistorie.',
      daily_source_unavailable:
        'Die Kurshistorie zu {identifier} war nicht abrufbar — mindestens ' +
        'eine Quelle hat nicht geantwortet.',
      fx_pair_not_found:
        'Keine der eingerichteten Quellen führt den Kurs {base}/{quote}.',
      fx_source_unavailable:
        'Der Kurs {base}/{quote} war nicht abrufbar — mindestens eine Quelle ' +
        'hat nicht geantwortet.',
      invalid_currency_code:
        '{base} und {quote} müssen dreibuchstabige Währungscodes sein.',
      invalid_isin_format: '{isin} hat nicht das Format einer ISIN.',
      /*
       * **Die einzige Identitätskennung, die nur hier entstehen kann.** Die
       * drei anderen — fehlendes, unbekanntes und nicht kanonisches Kürzel —
       * teilt der Aufnahmeweg mit dem Umzugsbericht; ihre Sätze stehen unter
       * `migration.reason` und werden von dort mitbenutzt (T-58).
       *
       * Ein mehrdeutiger Suffix entsteht dagegen nur beim Eintippen: Der
       * Umzugsbericht liest gespeicherte Symbole, und die sind bereits
       * entschieden.
       */
      ambiguous_exchange_suffix:
        'Das Börsenkürzel im Symbol passt auf mehrere Handelsplätze — ' +
        'welcher gemeint ist, sagt die Eingabe nicht.',
      /*
       * Seit T-139 antwortet jede Ablehnung der API mit Kennung. Die Sätze
       * darunter ersetzen die deutschen Backendtexte; `tests/
       * test_error_reason_catalogue.py` hält den Bestand gegen das Backend.
       */
      invalid_symbol_format: '{symbol} hat nicht die Form eines Symbols.',
      invalid_timestamp: '„{name}“ ist kein ISO-8601-Zeitpunkt: {value}.',
      time_range_reversed: 'Der Beginn {from} liegt nach dem Ende {to}.',
      isin_or_symbol_required: 'Gib genau eines an: ISIN oder Symbol.',
      refresh_in_progress: 'Eine Aktualisierung aller Papiere läuft bereits.',
      instrument_not_stored: '{identifier} ist nicht im Bestand.',
      listing_not_found: 'Zu dieser Listing-Kennung gibt es kein Papier im Bestand.',
      isin_taken: 'Die ISIN {isin} gehört bereits zu einem anderen Papier.',
      // Warum eine Quelle nicht arbeitet (`GET /sources`).
      source_unknown:
        'Diese Quelle gibt es nicht. Prüf den Namen in sources.yaml; bekannt sind: {known}.',
      source_role_unsupported:
        'Die Quelle beherrscht diese Rolle nicht. Entferne sie dort in sources.yaml.',
      source_not_built: 'Die Quelle wurde noch nicht gestartet.',
      source_not_ready: 'Die Quelle meldet: {message}',
      source_check_failed:
        'Die Quelle konnte nicht sagen, ob sie bereit ist. Das Serverprotokoll nennt den Grund.',
      source_construction_failed:
        'Die Quelle ließ sich nicht starten. Das Serverprotokoll nennt den Grund.',
      source_fields_invalid:
        'Die Quelle beschreibt ihre Detailfelder falsch. Das Serverprotokoll nennt den Grund.',
      source_exchanges_invalid:
        'Die Quelle beschreibt ihre Börsen falsch. Das Serverprotokoll nennt den Grund.',
      source_exchange_conflict:
        'Die Angaben der Quelle zur Börse {mic} widersprechen denen von StockInfo oder einer anderen Quelle.',
      source_exchange_unknown: 'Die Quelle nennt eine Börse, die StockInfo nicht kennt.',
      detail_number_required: '{field}: Hier ist eine endliche Zahl nötig.',
      detail_below_minimum: '{field}: Der Wert liegt unter dem Minimum {minimum}.',
      detail_above_maximum: '{field}: Der Wert liegt über dem Maximum {maximum}.',
      detail_boolean_required: '{field}: Hier ist Ja oder Nein nötig.',
      detail_text_required: '{field}: Hier ist ein nicht leerer Text nötig (höchstens {max_length} Zeichen).',
      detail_weights_required:
        '{field}: Hier ist eine Liste aus eindeutigen Namen und Anteilen über 0 Prozent nötig, zusammen höchstens 100 Prozent.',
      detail_currency_code_required: '{field}: Hier ist ein dreistelliger Währungscode nötig.',
      detail_currency_required: '{field}: Der Betrag braucht eine Währung.',
      detail_currency_not_allowed: '{field}: Dieses Feld trägt keine Währung.',
      detail_not_declared: '{field}: Dieses Feld gibt es für dieses Papier nicht.',
      detail_not_editable: '{field}: Dieses Feld lässt sich nicht von Hand ändern.',
      contract_unavailable: 'Die Vertragsbeschreibung der API ist nicht lesbar.',
      migration_not_pending:
        'Es steht kein Umzug aus, oder Umzug beziehungsweise Start laufen bereits.',
      migration_pending: 'Ein Datenumzug wartet auf Bestätigung; bis dahin ist StockInfo gesperrt.',
      startup_failed: 'StockInfo konnte nicht starten. Das Serverprotokoll nennt den Grund.',
      startup_running: 'StockInfo startet noch. Versuch es gleich noch einmal.',
      // Beide Sätze stehen auch in `app/access_guard.py`, für die Seite ohne Dashboard.
      host_not_allowed:
        'StockInfo kennt den Hostnamen {host} nicht. Trag ihn in die Einstellung ' +
        'ALLOWED_HOSTS ein und starte StockInfo neu, oder öffne StockInfo über die IP-Adresse.',
      foreign_origin:
        'StockInfo hat die Anfrage abgelehnt, weil sie von einer anderen Webseite kommt. ' +
        'Vertraust du ihr, trag ihre Adresse in die Einstellung CORS_ORIGINS ein und starte ' +
        'StockInfo neu.',
      identity_conflict:
        'Zwei gespeicherte Papiere beanspruchen dieselbe Identität — ' +
        'sie müssen erst zusammengeführt werden.',
      symbol_ambiguous:
        '{symbol} tragen mehrere Listings — die Wahl geht nur über die Listing-Kennung.',
      backup_not_found: 'Eine Sicherung namens {name} gibt es nicht.',
      backup_incompatible:
        '{name} passt nicht zur laufenden Instanz. Den genauen Grund nennt die Liste der Sicherungen.',
      backup_schema_too_new:
        '{name} stammt aus einer neueren StockInfo-Version und lässt sich hier nicht einspielen.',
      restore_failed: '{name} ließ sich beim Start nicht einspielen. Das Serverprotokoll nennt den Grund.',
      provenance_mismatch:
        'Der Bestand ist mit anderen Kursquellen entstanden, als jetzt eingerichtet sind. ' +
        'Hast du die Quellen nur ergänzt, ist nichts zu tun. Nach dem Einspielen eines ' +
        'fremden Backups können einzelne Papiere ohne neue Kurse bleiben.',
      /*
       * Der Rückfall für eine Kennung, die diese Oberfläche nicht kennt —
       * etwa aus einem neueren Backend oder einem Plugin. Vorher stand die
       * rohe Kennung im Toast; `instrument_not_found` als Satz zu lesen ist
       * schlechter als ein ehrliches „unbekannt" mit der Kennung dahinter.
       */
      unknown: 'Die Quelle meldet einen Fehler, den diese Oberfläche nicht kennt: {code}.',
    },
  },
  /*
   * Kurzerklärungen am Begriff — zwei, drei Sätze dort, wo die Frage entsteht.
   * `more` und `openSetting` sind die beiden Verweise darin.
   */
  hints: {
    more: 'Mehr dazu →',
    openSetting: 'Zur Einstellung →',
  },
  overrides: {
    clear: 'Leeren',
    fromSource: 'Kommt aus der Quelle — von Hand nachgetragen wird nur, was dort fehlt.',
    markManual: 'Von Hand eingetragen — die Quelle liefert für dieses Papier nichts.',
    markShadowed:
      'Von Hand eingetragen: {value}. Angezeigt wird der Wert der Quelle — sie hat Vorrang. ' +
      'Die Eingabe bleibt gespeichert und greift wieder, sobald die Quelle nichts liefert.',
    removeOwn: 'Eigenen Wert entfernen',
  },
  drilldown: {
    tabsLabel: 'Ansicht für {name}',
    tabHistory: 'Kursverlauf',
    tabInfo: 'Zusatzinfos',
    fetchedAt: 'Stand der Quelle',
    source: 'Quelle',
    sourceCalculated: 'berechnet aus Tageskursen',
    /*
     * **Kein Text nennt eine Quelle beim Namen** — dieselbe Regel wie bei den
     * Fehlermeldungen unter `errors.reason`, nur eine Textgruppe weiter.
     *
     * Hier stand viermal „justETF". Im CSV-Profil heißt die Kennzahlen-Quelle
     * `metadata-file`, und die Zeile darüber zeigt das sogar korrekt an —
     * derselbe Aufklappbereich behauptete daneben justETF. Gesehen im
     * zweiten Browserlauf zu T-37.
     *
     * Seit T-141 bleibt davon nur die allgemeine Erklärung; die drei
     * Sonderfälle (keine ETF, keine ISIN, nichts geliefert) zeigte nur der
     * entfernte `MetricEditor`-Weg.
     */
    explain:
      'Die Kennzahlen holt die eingerichtete Quelle, wo sie welche hat. Von Hand ' +
      'lässt sich nur ergänzen, was sie nicht liefert — sie hat immer Vorrang.',
  },
  confirmDelete: {
    title: 'Asset löschen?',
    history: 'Keine Kurspunkte gespeichert. | 1 Kurspunkt geht verloren. | {count} Kurspunkte gehen verloren.',
    irreversible: 'Das lässt sich nicht rückgängig machen.',
  },

  /*
   * Der Identitäts-Umzug (T-21 Teil 3).
   *
   * `reason.*` sind die **stabilen Kennungen** aus `app/migration.py` — der
   * Server schickt die Kennung, der Satz steht hier. Genau deshalb heißt die
   * Regel „stabile Reason-Codes statt freier Texte": Ein Satz aus dem Backend
   * wäre in der zweiten Sprache sofort falsch.
   */
  migration: {
    checking: 'Zustand wird geprüft…',
    starting: 'Der Betrieb läuft an…',

    title: 'Der Bestand muss umgezogen werden',
    lead:
      'Jedes Papier bekommt eine eindeutige Identität aus Ticker und Börsenkürzel. ' +
      'Wo sich das alte Symbol nicht zweifelsfrei zerlegen lässt, wird es ' +
      'ausgelassen — geraten wird nicht.',

    balanceMigrating: 'Werden umgezogen',
    balanceUnchanged: 'Bleiben unverändert',
    balanceRejected: 'Verlassen den Bestand',

    removedTitle: 'Diese Papiere verlassen den Bestand',
    removedNote:
      'Sie stehen weiterhin im Bericht und lassen sich mit vollständiger Angabe ' +
      'wieder anlegen.',
    lossSummary:
      'Dabei entfallen {quotes} Intraday-Kurspunkte und {daily} Tagesschlusskurse.',
    rowLoss: '{quotes} Kurspunkte, {daily} Tagesschlusskurse',
    unknownReason: 'Grund, den diese Oberfläche nicht kennt: {code}',

    backupTitle: 'Vorher Backup erstellen',
    backupBody:
      'Der Umzug lässt sich nicht rückgängig machen. Erstelle ein Backup der Datenbank, ' +
      'bevor du bestätigst — danach sind die oben genannten Zeilen und ihre ' +
      'Kurse nur noch im Bericht vorhanden.',
    backupNow: 'Backup erstellen',
    backingUp: 'Backup wird erstellt…',
    backupDone: 'Backup erstellt. Du findest es unter Backup in den Einstellungen.',

    confirm: 'Umzug jetzt ausführen',
    confirming: 'Der Umzug läuft…',

    doneTitle: 'Der Umzug ist durch',
    doneLead: 'Der Bestand trägt jetzt durchgehend Ticker und Börsenkürzel.',
    doneNothingLost: 'Es musste kein Papier entfernt werden.',
    continue: 'Weiter zum Dashboard',

    startupFailedTitle: 'Umzug erledigt, Betrieb nicht angelaufen',
    startupFailedBody:
      'Die Daten sind umgezogen — daran ändert sich nichts. Der Hintergrund-Abruf ' +
      'für neue Kurse ist aber nicht gestartet, die Kurse würden also veralten. ' +
      'Ein weiterer Versuch startet nur den Betrieb, nicht den Umzug.',
    retry: 'Betrieb erneut starten',
    retrying: 'Der Betrieb wird gestartet…',

    downTitle: 'StockInfo ist nicht verfügbar',
    downBody: 'Prüfe, ob Server und Datenbank laufen, und lade die Seite neu.',
    confirmFailed: 'Der Umzug ließ sich nicht ausführen.',
    retryFailed: 'Der Betrieb ließ sich nicht starten.',

    reason: {
      symbol_without_exchange_suffix:
        'Dem Symbol fehlt das Börsenkürzel — aus ihm allein lässt sich der Handelsplatz nicht ableiten.',
      unknown_exchange_suffix:
        'Das Börsenkürzel im Symbol ist unbekannt und lässt sich keinem Handelsplatz zuordnen.',
      non_canonical_ticker:
        'Der Ticker entspricht nicht der kanonischen Schreibweise des Handelsplatzes.',
    },
  },
}
