# StockInfo licensing and provider

Copyright © 2026 Michael Mitterer.
Licensed under the **GNU Affero General Public License, version 3 only**
(SPDX: `AGPL-3.0-only`).

Author and copyright holder: **Michael Mitterer**.
Provider and licensor: **MangoLila GmbH**, Dorfstraße 112, 6363 Westendorf, Austria.
Contact: **office@MangoLila.at**.

MangoLila GmbH licenses StockInfo's own application code and accompanying
materials under the AGPL 3.0. Michael Mitterer retains authorship and copyright.

The independent [plugin API](plugin_api/LICENSE) and its
[example plugin](plugin_api/examples/us-example/LICENSE) are licensed under the
**Apache License 2.0** (SPDX: `Apache-2.0`).

## Contents

- [License text and source](#license-text-and-source)
- [Earlier versions](#earlier-versions)
- [Use, changes and redistribution](#use-changes-and-redistribution)
- [Plugins](#plugins)
- [Commercial license](#commercial-license)
- [Contributions](#contributions)
- [Third-party components](#third-party-components)
- [MangoLila’s declaration for consumers](#mangolilas-declaration-for-consumers)

## License text and source

- [LICENSE](LICENSE): unmodified official text of the AGPL 3.0. It exists in
  English only.
- Original text: [Free Software Foundation](https://www.gnu.org/licenses/agpl-3.0.html).
- Source: the repository <https://github.com/MikeMitterer/stockinfo>.
- [Developer guide](docs/development.md#set-up-and-start): running and
  rebuilding the source;
  [Docker builds](docs/development.md#docker-image) use the same checkout.

Every Docker image contains the source code of exactly its version. In the
dashboard, **Settings → About → Source code of this version** downloads it; in
the image it is `/app/web/stockinfo-source.tgz`. The license documents are at
`/app/LICENSE`, `/app/LICENSING.md` and `/app/THIRD_PARTY_NOTICES.md`.

[↑ Contents](#contents)

## Earlier versions

The AGPL 3.0, version 3 only, applies from version 1.12.0 on. Versions already
published remain under the license they were published with:

| Versions | License |
|---|---|
| 1.2.0 to 1.11.0 | European Union Public Licence 1.2 (`EUPL-1.2`) |
| 1.0.0 and 1.1.0 | GNU AGPL 3.0 or later (`AGPL-3.0-or-later`) |
| 0.6.0 | MIT |

The plugin API and its example plugin were under MIT up to StockInfo 1.11.0
(plugin API 0.4.0). These versions remain under MIT.

[↑ Contents](#contents)

## Use, changes and redistribution

Personal and commercial use, modifications, redistribution, sale and hosting
are permitted without an additional paid license. Running StockInfo unchanged
on your own server creates no obligations.

**If you redistribute** StockInfo or a changed version, including as a container
image, keep the copyright and license notices, mark your changes with their
date and provide the corresponding source under the same license (Sections 4
to 6).

**If others use your changed version over a network**, offer them its source as
well (Section 13). `make build` packs the committed source of the build into the
image, so the link in the dashboard covers your changes too.

The license grants no rights to names or trademarks. The full license text
governs.

[↑ Contents](#contents)

## Plugins

**A plugin may have any license,** including a closed-source one, if it uses
StockInfo only through the [plugin API](plugin_api/).

This is an additional permission under Section 7 of the AGPL 3.0: You may
combine StockInfo with such plugins, run the combination, offer it over a
network and redistribute it. The AGPL then does not require you to license the
plugins under the AGPL or to provide their source.

The permission covers the plugins only. StockInfo itself, changed or
unchanged, remains under the AGPL 3.0. A plugin that contains or imports code
from StockInfo outside the plugin API is not covered.

[↑ Contents](#contents)

## Commercial license

A license without the obligations of the AGPL is available on request, for
example to ship StockInfo as part of a closed-source product. Write to
**office@MangoLila.at**.

[↑ Contents](#contents)

## Contributions

Contributions from others are accepted only after a written agreement with
MangoLila GmbH. The agreement allows publishing the contribution under the
AGPL 3.0 and under a commercial license. Contributors keep their copyright.

Reports of problems and suggestions need no agreement.

[↑ Contents](#contents)

## Third-party components

StockInfo is delivered with third-party components. They retain their own
licenses; the notices are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

[↑ Contents](#contents)

## MangoLila's declaration for consumers

StockInfo is provided free of charge. MangoLila GmbH asks for neither payment
nor personal data in return.

The warranty and liability exclusions in Sections 15 and 16 of the license also
apply in dealings with consumers, to the extent permitted by law. Mandatory
statutory rights remain unaffected. In particular:

- Liability for intent and gross negligence and for personal injury is not
  excluded or limited (§ 6 (1) no. 9 of the Austrian Consumer Protection Act,
  KSchG).
- Liability under the Austrian Product Liability Act (PHG) remains unaffected.
- Statutory warranty rights that cannot be excluded in advance remain
  unaffected (§ 9 KSchG).

The Austrian Consumer Warranty Act (VGG) does not apply to software offered
under a free and open-source licence if the consumer makes no payment and
personal data is processed only to improve the security, compatibility or
interoperability of that software (§ 1 (2) no. 7 VGG). This exception concerns
the VGG only; it does not exclude other consumer rights.

MangoLila GmbH does not provide an additional voluntary guarantee.

StockInfo shows market data from external sources. It does not consider your
personal circumstances, does not provide personal investment advice and does
not place orders. Check important figures against the original source before
making a decision.

This declaration is made by MangoLila GmbH on its own behalf and responsibility.
It imposes no additional obligations on the author, other contributors or
redistributors and does not restrict any rights granted by the license.

**Deutsche Fassung der Erklärung:** StockInfo wird unentgeltlich
bereitgestellt. MangoLila GmbH verlangt dafür weder eine Zahlung noch
personenbezogene Daten.

Die Gewährleistungs- und Haftungsausschlüsse der Abschnitte 15 und 16 der
Lizenz gelten auch gegenüber Verbrauchern, soweit das Gesetz es zulässt.
Zwingende gesetzliche Rechte bleiben unberührt. Insbesondere gilt:

- Die Haftung für Vorsatz und grobe Fahrlässigkeit sowie für Personenschäden
  wird weder ausgeschlossen noch eingeschränkt (§ 6 Abs. 1 Z 9 KSchG).
- Die Haftung nach dem Produkthaftungsgesetz (PHG) bleibt unberührt.
- Gesetzliche Gewährleistungsrechte, die vor Kenntnis des Mangels nicht
  ausgeschlossen werden können, bleiben unberührt (§ 9 KSchG).

Das Verbrauchergewährleistungsgesetz (VGG) gilt nicht für Software, die im
Rahmen einer freien und quelloffenen Lizenz angeboten wird, sofern der
Verbraucher keine Zahlung leistet und seine personenbezogenen Daten nur zur
Verbesserung der Sicherheit, Kompatibilität oder Interoperabilität dieser
Software verarbeitet werden (§ 1 Abs. 2 Z 7 VGG). Diese Ausnahme betrifft nur
das VGG; andere Verbraucherrechte schließt sie nicht aus.

Eine zusätzliche freiwillige Garantie übernimmt MangoLila GmbH nicht.

StockInfo zeigt Marktdaten aus externen Quellen. Es berücksichtigt deine
persönliche Situation nicht, bietet keine persönliche Anlageberatung und führt
keine Orders aus. Prüfe wichtige Angaben vor einer Entscheidung bei der
ursprünglichen Quelle.

Diese Erklärung gibt MangoLila GmbH im eigenen Namen und auf eigene
Verantwortung ab. Sie begründet keine zusätzlichen Pflichten des Urhebers,
anderer Mitwirkender oder Weiterverbreiter und schränkt die durch die Lizenz
eingeräumten Rechte nicht ein.

[↑ Contents](#contents)
