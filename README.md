<div align="center">

<img src="dashboard/public/stockinfo-icon.png" alt="StockInfo icon" width="96" height="96">

# StockInfo

**Self-hosted stock and ETF quotes with a REST API and a web dashboard.**

English · [Deutsch](README.de.md)

[Features](#features) · [Quick start](#quick-start) · [Configuration](#configuration) · [Docker guide](docker/README.md) · [Developer guide](docs/development.md)

</div>

StockInfo fetches stock and ETF quotes, keeps them in a local database and
serves them as JSON. You query by ISIN or by symbol and exchange; the answer
contains price, currency, time, name and, for ETFs, metrics such as TER,
provider and fund size.

A web dashboard shows your instruments, price charts and fund metrics, in
English and German. Scripts, spreadsheets and other apps use the REST API.

![StockInfo dashboard](unraid/screenshots/dashboard.png)

_The **Assets** page: every instrument with its latest price and metrics. A
click on a row opens its price history right below._

> [!WARNING]
> StockInfo has no login: anyone who can reach it can change or delete its
> data. Do not put it on the internet. Run it only in your home network and
> connect from outside through a VPN, for example WireGuard or Tailscale.

## Contents

- [Features](#features)
- [Data sources](#data-sources)
- [StockPortfolio: the companion app](#stockportfolio-the-companion-app)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Development](#development)
- [Further documentation](#further-documentation)
- [Support](#support)
- [License](#license)

## Features

- **Quotes by ISIN or symbol** – European and US stocks and ETFs; the
  preferred exchange is configurable (default Xetra).
- **Indices as a benchmark** – such as the MSCI World and MSCI ACWI, with daily
  closes back to the start of the source. The "?" next to the input field leads
  to the help page, where you copy the symbol of an index.
- **Automatic updates** – a background job refreshes all known instruments
  at a set interval; repeated requests are answered from the local database.
- **Price history** – the current price with its change since the last close,
  and a chart of end-of-day closes from one week to "Max".
- **Fund and stock metrics** – volume and 1-year volatility; for ETFs also
  TER, provider, replication, fund size, domicile, fund currency and
  distribution policy.
- **Countries and sectors** – the largest shares of an ETF with their reporting
  date, each on its own tab in the detail area, and in the API.
- **[Your own values](#your-own-values)** – fill in what no source provides;
  a source value takes precedence.
- **Assets page** – grouped by type, with groups you can collapse; sortable
  columns, links to each instrument's profile on extraETF and Yahoo Finance,
  and the JSON answer of each request to copy.
- **Exchange rates** – the **FX** page and `GET /fx` convert between
  currencies; `GET /fx/history` returns past rates, for USD/EUR back to 1948.
- **Live analysis** – the **Analysis** page measures each configured source
  role by role, bypassing the cache.
- **Trading venues** – the **Exchanges** page lists exchange suffixes, regions
  and currencies.
- **Settings** – **Appearance** (14 themes), **Language** (English, German,
  or follow the browser), **API & Links**, **Backups** of the database,
  **Environment** (current configuration) and **About**.
- **Configurable sources and plugins** – replace or extend the default
  sources, or run on a file you maintain yourself.

### Your own values

Whatever the sources do not deliver can be entered by hand: open a row and
choose the **Details** tab. A manual value fills a gap and never overwrites a
source value; it applies again as soon as the source stops providing one.
This is the intended route for TER and fund size of ETFs outside Europe,
which no free source states reliably.

Countries and sectors work the other way round: your own list replaces the
source's until you remove it. It is set through the
[API](docs/rest-core-contract.md#länder--und-sektorgewichtung).

![Detail area](unraid/screenshots/detail-area.png)

[↑ Contents](#contents)

## Data sources

The default setup uses these free sources:

| Source | Used for |
|---|---|
| **Yahoo Finance** | prices, currency, volume, name and daily closes for stocks, ETFs and indices; fund provider for ETFs outside Europe |
| **justETF** | metrics of European (UCITS) ETFs: TER, provider, replication, fund size in millions of EUR, 1-year volatility, distribution policy, largest countries and sectors |
| **OpenFIGI** | finds the listing of an ISIN at your preferred exchange |
| **Yahoo search** | fallback when OpenFIGI cannot resolve an instrument |
| **Deutsche Bundesbank** | past exchange rates: ECB reference rates since 1999, before that Frankfurt rates with the Deutsche Mark in place of the euro |

Sources are set in `sources.yaml` next to the database. A bundled file source
can supply data you maintain yourself, as a fallback or on its own.

See [source configuration](docs/plugins.md) and the
[plugin author guide](docs/plugin-authors.md).

**No official APIs.** justETF and Yahoo Finance offer no public API for this
data. StockInfo reads their public web pages through the open-source
libraries `justetf-scraping` and `yfinance`. justETF's terms of use, for
example, forbid automated price queries and excessive load. MSCI allows its
index data to be used for information and non-commercial purposes only.

StockInfo fetches no prices from justETF, only fund data: once per ETF every
`METADATA_TTL_DAYS` (default 7), plus when you refresh a single instrument by
hand or run a live analysis.

Whoever runs StockInfo is responsible for using these sources in line
with the providers' terms.

To avoid them, remove them from `sources.yaml` or
use the file-only profile.

[↑ Contents](#contents)

## StockPortfolio: the companion app

StockInfo works on its own. The optional
[StockPortfolio](https://github.com/MikeMitterer/stockportfolio) manages your
own portfolios: it values your positions, shows how far they are from their
target allocation and calculates rebalancing trades. It needs StockInfo for
every price, exchange rate and fund metric.

```mermaid
flowchart LR
    Browser --> SP["StockPortfolio"]
    Browser --> SI["StockInfo<br/>(dashboard + REST API)"]
    Scripts["Scripts, spreadsheets"] --> SI
    SP -- "prices, FX rates,<br/>fund data, history" --> SI
    SI --> DB[("SQLite<br/>/data")]
    SI --> SRC["Yahoo Finance, justETF,<br/>OpenFIGI, your files"]
```

| | StockInfo | StockPortfolio |
|---|---|---|
| Purpose | Quotes, price history, fund metrics | Portfolios, valuation, rebalancing |
| Runs on its own | Yes | No – needs StockInfo |
| Docker image | [`mangolila/stockinfo`](https://hub.docker.com/r/mangolila/stockinfo) | [`mangolila/stockportfolio`](https://hub.docker.com/r/mangolila/stockportfolio) |

Set up StockInfo first, then StockPortfolio.

StockPortfolio's [setup guide](https://github.com/MikeMitterer/stockportfolio#setup)
explains how to point it at your StockInfo address.

[↑ Contents](#contents)

## Quick start

You need Docker. The image contains the backend, the dashboard and all
dependencies.

```bash
docker run -d \
  --name stockinfo \
  --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  -v stockinfo-data:/data \
  mangolila/stockinfo:latest
```

Open <http://localhost:8000/> for the dashboard and
<http://localhost:8000/docs> for the interactive API documentation. A first
query:

```bash
curl http://localhost:8000/quote/IE00B3RBWM25
```

The example is reachable only from the Docker host. The
[Docker guide](docker/README.md) explains access from your home network,
Docker Compose, data and permissions, updates, backups and security.

For Unraid, see the [Unraid guide](unraid/README.md).

[↑ Contents](#contents)

## Configuration

| Setting | Default | Meaning |
|---|---|---|
| Port `8000/tcp` | `8000` | Dashboard and REST API; map it to any host port |
| `/data` volume | – | Database, source configuration and backups; keep it when updating |
| `DEFAULT_EXCHANGE` | `XETR` | Preferred exchange for ISIN queries (MIC code) |
| `REFRESH_INTERVAL_HOURS` | `6` | Interval of the background refresh, which also runs at startup; `REFRESH_INTERVAL_MINUTES` takes precedence |
| `OPENFIGI_API_KEY` | empty | Optional key for a higher OpenFIGI rate limit |

All settings are described in the [Docker guide](docker/README.md#configuration).

[↑ Contents](#contents)

## Development

Setup, commands, the REST API reference, tests and the release process are
described in the [developer guide](docs/development.md).

[↑ Contents](#contents)

## Further documentation

- [Docker guide](docker/README.md) – container setup, configuration, security, backups and updates
- [Unraid guide](unraid/README.md) – installation through Unraid Apps
- [Source configuration](docs/plugins.md) – source chains, file source and plugins (German)
- [Plugin author guide](docs/plugin-authors.md) – writing your own source
- [REST contract](docs/rest-core-contract.md) – what the API promises (German)
- [Developer guide](docs/development.md) – setup, REST API, tests and releases
- [Changelog](CHANGELOG.md) and [release notes](docs/release-notes.md) – changes per release

[↑ Contents](#contents)

## Support

StockInfo is built for its author's own use and shared free of charge.

[Issues](https://github.com/MikeMitterer/stockinfo/issues) and pull requests
are read, but there is no promise of a reply, a fix or a new feature.

[↑ Contents](#contents)

## License

Copyright © 2026 Michael Mitterer. **MangoLila GmbH** is the provider and
licensor.

StockInfo is licensed under the **[GNU AGPL 3.0](LICENSE)**, version 3 only.
It permits personal and commercial use, changes, redistribution, sale and
hosting without a paid license. Running StockInfo unchanged on your own server
creates no obligations.

If you redistribute StockInfo or a changed version, keep the copyright and
license notices, mark your changes and provide the corresponding source under
the same license. If others use your changed version over a network, offer
them its source as well.

A commercial license without these obligations is available on request.

The warranty and liability exclusions in Sections 15 and 16 of the license
also apply to consumers, as far as the law permits. Mandatory rights remain
unaffected, including liability for intent, gross negligence, personal injury
and product liability. No additional guarantee is given.

Versions before 1.12.0 remain under
[their earlier license](LICENSING.md#earlier-versions).

The independent [`plugin_api/`](plugin_api/) package remains under
[Apache 2.0](plugin_api/LICENSE). Third-party components retain their own
licenses.

Contact: **office@MangoLila.at**.

Details: [LICENSE](LICENSE) · [Provider and consumer
declaration](LICENSING.md) · [Third-party
notices](THIRD_PARTY_NOTICES.md)

[↑ Contents](#contents)
