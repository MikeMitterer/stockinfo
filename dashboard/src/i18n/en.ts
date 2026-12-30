import type { de } from './de'

/** Englischer Message-Katalog — muss dem Schema von `de` entsprechen. */
/** Die fünf Rollen der Quellenkette — einmal benannt, siehe die deutsche Fassung. */
const roles = {
  resolvers: 'Resolution',
  quotes: 'Quote',
  daily: 'Daily series',
  etf_meta: 'Metadata',
  fx: 'FX',
}

export const en = {
  details: {
    loading: 'Loading fields…',
    editField: 'Edit {field}',
    currency: 'Currency',
    shadowed: 'The source takes precedence over your value {value}.',
    loadFailed: 'Could not load field definitions.',
    empty: 'No detail fields are declared for this instrument.',
    amountMillions: '{amount} million {currency}',
  },
  weights: {
    remainder: 'Other',
    asOf: 'As of {date}',
    ownAsOf: 'Your value from {date}',
  },
  sectors: {
    business_services: 'Business services',
    consumer_cyclicals: 'Consumer cyclicals',
    consumer_non_cyclicals: 'Consumer non-cyclicals',
    consumer_services: 'Consumer services',
    energy: 'Energy',
    finance: 'Finance',
    healthcare: 'Healthcare',
    industrials: 'Industrials',
    non_corporate: 'Non-corporate',
    non_energy_materials: 'Non-energy materials',
    technology: 'Technology',
    telecommunication: 'Telecommunication',
    utilities: 'Utilities',
  },
  /*
   * Wortmarke in zwei Teilen: Farbig ist der Teil, der die App
   * unterscheidet — "Stock" teilen sich alle. Getrennt im Katalog und
   * nicht im Template zerschnitten, sonst wandert die Teilung nicht mit
   * dem Namen.
   */
  app: { brandLead: 'Stock', brandAccent: 'Info' },

  /* The placeholder for an empty cell — see the German file. */
  common: { noValue: '-', percent: '{value} %', loading: 'Loading data' },
  instrumentTypes: {
    stock: 'Stock',
    etf: 'ETF',
    etc: 'ETC',
    fund: 'Fund',
    crypto: 'Crypto',
    bond: 'Bond',
    index: 'Index',
    future: 'Future',
    option: 'Option',
  },
  instrumentGroups: {
    stock: 'Stocks',
    etf: 'ETFs',
    etc: 'ETCs',
    fund: 'Funds',
    crypto: 'Crypto',
    bond: 'Bonds',
    index: 'Indices',
  },

  nav: {
    assets: 'Assets',
    exchanges: 'Exchanges',
    analysis: 'Analysis',
    fx: 'FX',
    home: 'Go to start page',
    settings: 'Settings',
  },
  toolbar: {
    placeholder: 'ISIN or symbol (e.g. VGWL.DE)',
    add: 'Add',
    refreshAll: 'Refresh all',
    // The hint next to the field: one example per kind of input.
    inputHint: 'What can I enter here?',
    inputIsin: 'ISIN',
    inputSymbol: 'Symbol with exchange suffix',
    inputPair: 'Crypto pair',
    inputIndexWorld: 'MSCI World index',
    inputIndexAcwi: 'MSCI ACWI index',
  },
  table: {
    title: 'Assets',
    empty: 'No securities cached yet — add one above by ISIN or symbol.',
    dataNotice: 'Displayed prices and metrics may be delayed, incomplete or incorrect. Displayed prices are not binding trading prices. Check important information against the original source and your own entries before making a decision. StockInfo cannot guarantee its accuracy; statutory rules on warranties and liability apply.',
    colSymbol: 'Symbol',
    toggleDetails: 'Show/hide details',
    colIsin: 'ISIN',
    /* Die eine Erklärung für beide Darstellungsformen — siehe die deutsche Fassung. */
    noIsinReason:
      'A hyphen means there is no ISIN: currency pairs and indices are identified by their symbol. You do not need to add anything here.',
    noSymbolReason:
      'A hyphen means there is no exchange symbol: some instruments — an OTC bond, say — are identified by their ISIN alone.',
    colName: 'Name',
    colType: 'Type',
    colPrice: 'Price',
    colTer: 'TER',
    colVola: 'Vola 1y',
    colAccumulating: 'Acc.',
    yes: 'Yes',
    no: 'No',
    addIsin: 'Add ISIN',
    addIsinShort: '+ ISIN',
    jsonShort: 'JSON',
    extraetfShort: 'eETF',
    yahooShort: 'Y!',
    isinPlaceholder: 'Enter ISIN',
    isinInvalid: 'invalid ISIN',
    save: 'Save',
    cancel: 'Cancel',
    showJson: 'Show JSON response',
    extraetfProfile: 'extraETF profile',
    yahooFinance: 'Yahoo Finance',
    refresh: 'Refresh',
    remove: 'Delete',
    more: 'more',
    less: 'less',
    details: 'More metrics',
    sortBy: 'Sort by',
    sortNone: 'No sorting',
    sortAsc: 'Ascending',
    sortDesc: 'Descending',
    groupUntyped: 'No type',
    collapseAllGroups: 'Collapse all groups',
    expandAllGroups: 'Expand all groups',
  },
  chart: {
    priceLabel: 'Price',
    startLabel: 'Start',
    since: 'since {date}',
    loading: 'Loading…',
    empty: 'No history in the selected range.',
    single: 'Only one price in the selected range so far: {price} ({time}).',
    periodChange: 'In this period',
    vsStart: 'vs. start',
    canvasLabel: 'Price history {symbol}, {range}',
    canvasLabelChange: 'Price history {symbol}, {range}: {change}',
    rangeLabel: 'Period',
    ranges: {
      oneWeek: '1W',
      oneMonth: '1M',
      threeMonths: '3M',
      oneYear: '1Y',
      max: 'Max',
    },
  },
  confirmExchange: {
    title: 'Found on another exchange',
    found: '{identifier} was not found on your preferred exchange, {exchange}.',
    alternative: 'As an alternative, I suggest {exchange} in {currency}.',
    confirm: 'Accept',
  },
  exchanges: {
    pluginHint: 'Plugins can add further trading venues and MICs. See the {guide} to learn how.',
    pluginGuide: 'plugin author guide',
    title: 'Trading venues',
    hint: 'Use the ticker and app suffix, e.g. {alias}. You can also use the MIC: {mic}.',
    yamlHint: 'The YAML file only provides quotes for stored securities.',
    colSuffix: 'App suffix',
    colExchange: 'Trading venue',
    default: 'Default',
    penceNote: 'London often trades in pence (1/100 GBP).',
    mic: 'MIC',
    support: 'Quote source',
    reload: 'Reload',
    search: 'Search MIC, venue or source',
    empty: 'No trading venues found.',
    unspecified: 'Unspecified',
    noSupport: 'Not covered by the current profile',
    unspecifiedHint: 'Exchange coverage is unknown for these quote sources.',
    yamlRefreshInfo: 'After adding quotes for more trading venues to the YAML file, click “Reload”. The newly covered MICs will then appear. The YAML-only profile makes no online requests.',
    sourceInfo: 'About the quote sources',
    marketInfo: 'This source offers quotes for the assigned trading venues. Quotes may be missing for individual securities.',
    inventoryInfo: 'This source only supplies stored prices or the latest recorded closing price. This does not imply general exchange coverage.',
    showUnavailable: 'Show exchanges not covered',
    regions: {
      germany: 'Germany',
      usa: 'USA',
      europe: 'Europe',
      global: 'Global',
    },
    yamlFile: 'YAML file',
  },
  env: {
    title: 'Environment',
    refreshNote:
      'Automatic quote refresh: a background scheduler refreshes the quotes of all cached ' +
      'instruments at startup and then every {minutes} minutes (refresh interval, ' +
      'configurable via settings). ' +
      'Independently, the cache TTL applies to every request — quotes older than the TTL ' +
      'are fetched fresh from the source right away.',
    version: 'Version',
    dbPath: 'DB path',
    cacheTtl: 'Cache TTL (h)',
    refreshInterval: 'Refresh interval (min)',
    metadataTtl: 'Metadata TTL (d)',
    defaultExchange: 'Default exchange',
    strictExchange: 'Strict exchange',
    strictExchangeHint:
      'When on (yes): quotes are queried only at the default exchange — if resolution ' +
      'finds nothing there, it returns an error (404) instead of falling back to ' +
      'another exchange.',
    hostPort: 'Host:Port',
    openfigiKeySet: 'OpenFIGI key set',
    yes: 'yes',
    no: 'no',
    sourceNote:
      'These values come from environment variables or the .env file (in Docker: ' +
      'the container environment), read at startup. Template of all keys: {example}.',
  },
  analysis: {
    title: 'Live analysis',
    /* „Externe Abfragen" stand hier zu Unrecht — siehe die deutsche Fassung. */
    hint: 'Measures the configured source chain role by role — bypassing the cache.',
    pickInstrument: 'Pick instrument',
    orEnter: 'or enter ISIN/symbol',
    placeholder: 'ISIN or symbol (e.g. EUNL.DE)',
    run: 'Analyze',
    running: 'Measuring…',
    rows: 'no rows | 1 row | {count} rows',
    unsupported: 'instrument type {type} is not supported',
    failed: 'Where it says “error”, the source could not answer. The server log names the reason.',
    unusable: 'These sources are configured but not working',
    /* Rolle übersetzt, Quellenname roh — siehe die deutsche Fassung. */
    colRole: 'Role',
    colSource: 'Source',
    role: roles,
    status: {
      ok: 'answered',
      empty: 'nothing',
      error: 'error',
      skipped: 'not asked',
    },
    colSeconds: 'Duration',
    colStatus: 'Status',
    total: 'Total',
    seconds: '{value} s',
    empty: 'No measurement yet — pick an instrument and click “Analyze”.',
  },
  fx: {
    title: 'FX',
    hint: 'Rate 1 base = x quote. Example: EUR→USD ≈ 1.15.',
    amount: 'Amount',
    base: 'Base', quote: 'Quote', swap: 'Swap',
    convert: 'Convert', converting: 'Fetching…',
    quoteTime: 'Quote time', source: 'Source', status: 'Status',
    fresh: 'fresh', stale: 'stale',
  },
  links: {
    title: 'API & Links',
    base: 'Base:',
    swagger: 'Swagger UI (/docs)',
    openapi: 'OpenAPI (JSON)',
    health: 'Health',
    project: 'Project',
    repo: 'GitHub repo',
    issues: 'Issues',
  },
  themes: {
    title: 'Theme',
    hint: 'Your selection is saved and restored on the next start.',
    active: 'active',
    /*
     * Die Kennungen kommen aus dem Fundament; hier stehen nur die
     * Worte. Fehlt eines, zeigt die Kachel die Kennung — besser als
     * eine leere Beschriftung.
     */
    names: {
      mangolila: 'MangoLila',
      amber: 'Amber',
      petrol: 'Petrol',
      classic: 'Classic',
      macos: 'macOS',
      slate: 'Slate',
      ocean: 'Ocean',
      forest: 'Forest',
      aurora: 'Aurora',
      carbon: 'Carbon',
      paper: 'Paper',
      sepia: 'Sepia',
      meadow: 'Meadow',
      mono: 'Mono',
    },
  },
  language: {
    title: 'Language',
    de: 'German',
    en: 'English',
  },
  backups: {
    title: 'Database backups',
    sizeKb: '{value} kB',
    hint:
      '{keep} backups are kept; the oldest gives way when the next one is ' +
      'created. Backups are taken on demand, not on a schedule.',
    create: 'Back up now',
    restore: 'Restore',
    empty: 'No backup yet.',
    colCreated: 'Created',
    colSize: 'Size',
    colFit: 'Fit',
    fits: 'matches the running source setup',
    reason: {
      backup_schema_too_new: 'Schema {version} is newer than this app ({app})',
      backup_fingerprint_mismatch: 'Manifest and database name different fingerprints',
      backup_data_version_differ: 'Incompatible plugin data version',
      line: '{field}: there {theirs}, here {ours}',
      none: '—',
    },
    /* Der Neustart steht vor der Entscheidung — siehe die deutsche Fassung. */
    confirmTitle: 'Restore?',
    confirmBody: '{name} will be applied on the next start.',
    confirmRestart:
      'This requires restarting the app. Until then the current data keeps ' +
      'running unchanged.',
    confirmYes: 'Schedule',
    confirmNo: 'Cancel',
    forceLabel: 'Restore anyway — {reason}',
    pending: 'A restart is pending: {name} will be applied on the next start.',
    failed: 'Restoring failed. {reason} It will not be retried.',
  },
  settings: {
    sectionLabel: 'Settings section',
    tab: {
      appearance: 'Appearance',
      language: 'Language',
      links: 'API & Links',
      backups: 'Backups',
      environment: 'Environment',
      about: 'About',
    },
    language: {
      hint:
        'Without an explicit choice the language follows the browser. A selection ' +
        'here is saved and restored on next start.',
    },
  },
  status: {
    poweredBy: 'powered by',
    about: 'About StockInfo',
    version: 'v{version}',
    instruments: 'no instruments | one instrument | {count} instruments',
    /* Which role this names — see the German file. */
    quoteChain: 'Quotes: {chain}',
    online: 'Online',
    checking: 'Checking…',
    offline: 'Offline',
  },
  outage: {
    title: 'StockInfo is not responding',
    text: 'Prices and changes are not getting through right now. The overview reloads by itself as soon as StockInfo responds again.',
    recheck: 'Check again',
  },
  about: {
    title: 'About StockInfo',
    providerName: 'MangoLila GmbH',
    providerStreet: 'Dorfstraße 112',
    providerCity: '6363 Westendorf',
    providerCountry: 'Austria',
    websiteLink: 'www.mangolila.at',
    intro: 'StockInfo shows quotes and metrics from external sources and your own entries.',
    data: 'Data may be missing, outdated or incorrect. Displayed prices are not binding trading prices.',
    use: 'Check important figures against the original source before making a decision. StockInfo does not consider your personal circumstances and does not provide personal investment advice.',
    legal: 'The software is licensed under the GNU AGPL 3.0. You may use, change and share it. MangoLila’s consumer declaration explains the applicable warranty and liability rules.',
    licenseLink: 'GNU AGPL 3.0',
    sourceLink: 'Source code of this version',
    licensingLink: 'Licensing and consumer declaration',
    financialContentLink: 'MangoLila: Financial content disclaimer (German)',
  },
  json: {
    title: 'JSON — {symbol}',
    copyUrl: 'Copy URL',
    copyJson: 'Copy JSON',
    loading: 'Loading…',
  },
  copy: {
    label: 'Copy {text}',
    done: 'copied ✓',
    failed: 'Copying did not work. Select the text and copy it by hand.',
  },
  indexHelp: {
    title: 'Help: Indices',
    intro:
      'You can add an index such as the MSCI World as a benchmark. ' +
      'Copy its symbol here and paste it into the input field under {assets}.',
    listTitle: 'Indices with a long price history',
    listText: 'These indices let you compare over a longer period.',
    groups: { msci: 'MSCI', america: 'USA', europe: 'Europe', asia: 'Asia' },
    build: 'Build another MSCI symbol',
    buildText: 'Most combinations only have the current price. Those with a long price history are already listed above.',
    index: 'Index',
    ownNumber: 'Own MSCI number',
    ownNumberPlaceholder: 'Number, e.g. 990100',
    numberMissing: 'Enter the number of the index first.',
    currency: 'Currency',
    variant: 'Variant',
    variants: {
      STRD: { name: 'Price', text: 'Price only, without dividends' },
      NETR: { name: 'Net', text: 'Dividends reinvested after withholding tax' },
      GRTR: { name: 'Gross', text: 'Dividends reinvested without tax deduction' },
    },
    result: 'Your symbol',
    status: {
      series: 'Long price history from {date}.',
      quote: 'Current price only, no past prices. That is not enough for a comparison over a longer period.',
      none: 'This combination has no price and cannot be added.',
      unknown: 'Not checked. Whether this number has prices only shows when you add it.',
    },
    seriesFor: 'A long price history exists for:',
    noSeries: 'This index has no long price history in any combination.',
    parts: {
      caret: 'Marks an index, always required',
      number: 'The number MSCI uses for the {name} index',
      ownNumber: 'Your MSCI number',
      currency: 'Currency the index is calculated in',
    },
    numbersTitle: 'Where do I find the number of an MSCI index?',
    numbersText:
      'In the address of its page at MSCI. Open {link}, for example: ' +
      'the address bar shows {number}. Then choose “Own MSCI number” above.',
    since: '{currency} · prices from {year}',
    withDividends: 'dividends included',
    checked:
      'Checked on {date} with the bundled online sources. ' +
      'Providers can change what they offer at any time.',
  },
  toast: {
    close: 'Close message',
  },
  errors: {
    title: 'Error',
    closesIn: 'closes in {n} s',
    instruments: 'Could not load instruments',
    environment: 'Could not load environment',
    exchanges: 'Exchanges could not be loaded',
    daily: 'Could not load daily history',
    refresh: 'Refresh failed',
    rawQuote: 'Request failed',
    addIdentifier: 'Adding “{identifier}” failed',
    refreshOne: 'Refresh failed',
    remove: 'Delete failed',
    setIsin: 'Could not save ISIN',
    analysis: 'Analysis failed',
    fx: 'Exchange rate could not be loaded',
    overrides: 'Could not save the metrics',
    backupsLoad: 'Could not load the backups',
    backupCreate: 'Backup failed',
    backupRestore: 'Restore failed',

    /* The reason behind the category above, keyed by `ErrorDetail.code`. */
    reason: {
      /* No text names a source: which ones answer is up to `sources.yaml`. */
      instrument_not_found:
        'None of the configured sources found a security for {identifier}.',
      unsupported_instrument_type:
        '{symbol} has the instrument type {instrument_type}. StockInfo does ' +
        'not currently accept it.',
      quote_currency_mismatch:
        '{symbol} is quoted in {expected} but the source delivered ' +
        '{delivered} — that is a different instrument.',
      identifier_empty: 'Nothing was entered.',
      exchange_not_covered: 'No quote source is available for {mic} in the current profile. See “Exchanges” for available venues.',
      identifier_unknown_form:
        '{identifier} is neither an ISIN nor a symbol with an exchange suffix.',
      /* `Unavailable` does not say the security exists — nobody could check. */
      quote_unavailable:
        'No source could look it up: {identifier}. Whether the security exists ' +
        'is therefore open.',
      /* Die vier paarweisen Kennungen — siehe die deutsche Fassung. */
      daily_series_not_found:
        'None of the configured sources carries a price history for {identifier}.',
      daily_source_unavailable:
        'The price history for {identifier} could not be fetched — at least ' +
        'one source did not answer.',
      fx_pair_not_found:
        'None of the configured sources carries the rate {base}/{quote}.',
      fx_source_unavailable:
        'The rate {base}/{quote} could not be fetched — at least one source ' +
        'did not answer.',
      invalid_currency_code:
        '{base} and {quote} must be three-letter currency codes.',
      invalid_isin_format: '{isin} is not shaped like an ISIN.',
      /*
       * The only identity code that can arise here alone. The other three —
       * missing, unknown and non-canonical suffix — are shared with the
       * migration report and read from `migration.reason` (T-58).
       */
      ambiguous_exchange_suffix:
        'The exchange suffix matches more than one venue — the input does ' +
        'not say which one is meant.',
      /* Since T-139 every API rejection is a code — see the German file. */
      invalid_symbol_format: '{symbol} is not shaped like a symbol.',
      invalid_timestamp: '“{name}” is not an ISO 8601 timestamp: {value}.',
      time_range_reversed: 'The start {from} lies after the end {to}.',
      isin_or_symbol_required: 'Please give exactly one of ISIN or symbol.',
      refresh_in_progress: 'A refresh of all instruments is already running.',
      instrument_not_stored: '{identifier} is not among the stored instruments.',
      listing_not_found: 'No stored instrument has this listing ID.',
      isin_taken: 'The ISIN {isin} already belongs to another instrument.',
      source_unknown:
        'This source does not exist. Check the name in sources.yaml; known sources: {known}.',
      source_role_unsupported:
        'The source does not support this role. Remove it from that role in sources.yaml.',
      source_not_built: 'The source has not been started yet.',
      source_not_ready: 'The source reports: {message}',
      source_check_failed:
        'The source could not say whether it is ready. The server log names the reason.',
      source_construction_failed:
        'The source could not be started. The server log names the reason.',
      source_fields_invalid:
        'The source describes its detail fields incorrectly. The server log names the reason.',
      source_exchanges_invalid:
        'The source describes its exchanges incorrectly. The server log names the reason.',
      source_exchange_conflict:
        'What the source says about exchange {mic} contradicts StockInfo or another source.',
      source_exchange_unknown: 'The source names an exchange that StockInfo does not know.',
      detail_number_required: '{field}: a finite number is required here.',
      detail_below_minimum: '{field}: the value is below the minimum {minimum}.',
      detail_above_maximum: '{field}: the value is above the maximum {maximum}.',
      detail_boolean_required: '{field}: yes or no is required here.',
      detail_text_required: '{field}: a non-empty text is required here (at most {max_length} characters).',
      detail_weights_required:
        '{field}: a list of unique names with shares above 0 percent is required here, at most 100 percent in total.',
      detail_currency_code_required: '{field}: a three-letter currency code is required here.',
      detail_currency_required: '{field}: the amount needs a currency.',
      detail_currency_not_allowed: '{field}: this field carries no currency.',
      detail_not_declared: '{field}: this field does not exist for this instrument.',
      detail_not_editable: '{field}: this field cannot be changed by hand.',
      contract_unavailable: 'The API contract description cannot be read.',
      migration_not_pending:
        'No migration is pending, or the migration or startup is already running.',
      migration_pending: 'A data migration awaits confirmation; until then StockInfo is locked.',
      startup_failed: 'StockInfo could not start. The server log names the reason.',
      startup_running: 'StockInfo is still starting. Please try again in a moment.',
      host_not_allowed:
        'StockInfo does not know the hostname {host}. Add it to the setting ALLOWED_HOSTS ' +
        'and restart StockInfo, or open StockInfo by its IP address.',
      foreign_origin:
        'StockInfo rejected the request because it comes from another website. If you trust ' +
        'it, add its address to the setting CORS_ORIGINS and restart StockInfo.',
      identity_conflict:
        'Two stored instruments claim the same identity — they have to be ' +
        'merged first.',
      symbol_ambiguous:
        '{symbol} is carried by several listings — choose one by its listing ID.',
      backup_not_found: 'There is no backup named {name}.',
      backup_incompatible:
        '{name} does not fit the running instance. The backup list names the exact reason.',
      backup_schema_too_new:
        '{name} comes from a newer StockInfo version and cannot be restored here.',
      restore_failed: '{name} could not be restored at startup. The server log names the reason.',
      provenance_mismatch:
        'This data was created with other quote sources than the ones set up now. ' +
        'If you only added sources, there is nothing to do. After restoring a backup ' +
        'from elsewhere, some securities may not receive new quotes.',
      /* Fallback for a code this UI does not know — from a newer backend or a plugin. */
      unknown: 'The source reports an error this interface does not know: {code}.',
    },
  },
  hints: {
    more: 'More about this →',
    openSetting: 'To the setting →',
  },
  overrides: {
    clear: 'Clear',
    fromSource: 'Comes from the data source — only missing values can be filled in by hand.',
    markManual: 'Entered by hand — the source has nothing for this instrument.',
    markShadowed:
      'Entered by hand: {value}. Shown is the value from the source — it takes precedence. ' +
      'Your entry stays stored and applies again as soon as the source has nothing.',
    removeOwn: 'Remove your entry',
  },
  drilldown: {
    tabsLabel: 'View for {name}',
    tabHistory: 'Price history',
    tabInfo: 'Details',
    fetchedAt: 'Source as of',
    source: 'Source',
    sourceCalculated: 'calculated from daily closes',
    /* No text names a source: which one answers is up to `sources.yaml`. */
    explain:
      'The configured source provides the figures where it has them. You can only ' +
      'fill in by hand what it does not provide — it always takes precedence.',
  },
  confirmDelete: {
    title: 'Delete asset?',
    history: 'No price points stored. | 1 price point will be lost. | {count} price points will be lost.',
    irreversible: 'This cannot be undone.',
  },

  /*
   * The identity migration (T-21 part 3).
   *
   * `reason.*` are the **stable codes** from `app/migration.py` — the server
   * sends the code, the sentence lives here. That is the whole point of
   * "stable reason codes instead of free text": a sentence coming from the
   * backend would be wrong in the second language immediately.
   */
  migration: {
    checking: 'Checking status…',
    starting: 'Service is starting…',

    title: 'The instruments need to be migrated',
    lead:
      'Every instrument gets a unique identity made of ticker and exchange code. ' +
      'Where the old symbol cannot be split beyond doubt, it is left out rather ' +
      'than guessed.',

    balanceMigrating: 'Will be migrated',
    balanceUnchanged: 'Stay unchanged',
    balanceRejected: 'Leave the portfolio',

    removedTitle: 'These instruments leave the portfolio',
    removedNote:
      'They remain in the report and can be added again with a complete identity.',
    lossSummary: 'This drops {quotes} intraday price points and {daily} daily closes.',
    rowLoss: '{quotes} price points, {daily} daily closes',
    unknownReason: 'A reason this interface does not know: {code}',

    backupTitle: 'Back up first',
    backupBody:
      'The migration cannot be undone. Back up the database before you confirm — ' +
      'afterwards the rows listed above and their prices exist only in the report.',
    backupNow: 'Create backup now',
    backingUp: 'Backing up…',
    backupDone: 'Backed up. The copy is with your backups.',

    confirm: 'Run the migration now',
    confirming: 'Migration running…',

    doneTitle: 'The migration is done',
    doneLead: 'Every instrument now carries a ticker and an exchange code.',
    doneNothingLost: 'No instrument had to be removed.',
    continue: 'Continue to the dashboard',

    startupFailedTitle: 'Migration done, service did not start',
    startupFailedBody:
      'The data has been migrated — that does not change. But the background ' +
      'refresh for new prices did not start, so prices would go stale. Trying ' +
      'again only starts the service, it does not repeat the migration.',
    retry: 'Start the service again',
    retrying: 'Starting the service…',

    downTitle: 'StockInfo is unavailable',
    downBody: 'Check that the server and database are running, then reload the page.',
    confirmFailed: 'The migration could not be run.',
    retryFailed: 'The service could not be started.',

    reason: {
      symbol_without_exchange_suffix:
        'The symbol has no exchange suffix — the trading venue cannot be derived from it alone.',
      unknown_exchange_suffix:
        'The exchange suffix in the symbol is unknown and matches no trading venue.',
      non_canonical_ticker:
        'The ticker does not match the canonical spelling of its trading venue.',
    },
  },
} satisfies typeof de
