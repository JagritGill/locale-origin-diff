# Related work

On December 7, 2026 UTC, we checked the personal project catalog and public
repositories, and searched GitHub and public documentation for locale
fallback, missing translations, translation catalog diffs and i18n checkers.

| Primary source | Documented overlap | What this small tool does differently |
| --- | --- | --- |
| [i18next fallback](https://www.i18next.com/principles/fallback) | A missing value can resolve through broader locale variants or a configured fallback language order. | We don't run i18next or infer variants. Given two explicit ordered graphs, we compare wording equality separately from source locale and route. |
| [Lingual i18n-check](https://github.com/lingualdev/i18n-check) | Compares source and target catalogs and finds missing/broken translations, including in CI. | We compare effective resolution across two snapshots for selected locale/key pairs, including a present value whose winning locale changed. No ICU/i18next format validation. |
| [Activist i18n-check](https://github.com/activist-org/i18n-check) | A Python tool for validating JSON-based localization keys and values. | Here the main unit is the winning fallback and its path before vs. after, not catalog consistency in isolation. |
| [FormatJS fallback](https://formatjs.github.io/docs/react-intl/api/#message-formatting-fallbacks) | Defines fallback stages when rendering a translated message. | This is an offline report for a smaller plain-string model, not a message formatter, default-message implementation or framework parity tool. |

The synthetic Canadian-French example has the same “OK” wording but a new
supplier locale. Checking only missing keys or rendered-string equality
would not show that provenance change. This is a limited comparison of
documented behaviors, not a claim of worldwide uniqueness. No comparator
source, fixture or asset was copied or installed. See [NOTICE](../NOTICE.md).
