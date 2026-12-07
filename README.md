# locale-origin-diff

**See when a translation starts coming from a different locale, even if
the words on screen stay exactly the same.**

Suppose a French Canadian screen says “OK”. You remove its local
translation and regular French supplies the same “OK”. A screenshot
comparison sees no change, but the screen now depends on the French
catalog. locale-origin-diff tells you where each watched string comes
from before and after, and flags strings that actually changed or vanished.

## Try it

From this repository on macOS or Linux with Python 3.13+, no installation:

~~~sh
python3 -B -m locale_origin_diff examples/changed.json
~~~

~~~text
fr-CA button: origin_changed [fr-CA] -> [fr-CA > fr]
fr-CA contact: newly_resolved [(missing)] -> [fr-CA > fr]
fr-CA help: newly_missing [fr-CA > fr] -> [(missing)]
fr-CA note: route_changed [fr-CA > fr > en] -> [fr-CA > en]
fr-CA title: text_changed [fr-CA] -> [fr-CA > fr]
~~~

Use [unchanged.json](examples/unchanged.json) to see an intentionally
empty translation and a persistently missing key. Use [changed.json](examples/changed.json)
for the complete synthetic example.

~~~sh
python3 -B -m locale_origin_diff --json - < examples/changed.json
python3 -B -m locale_origin_diff --json examples/unchanged.json
~~~

Exit **0**: no difference in watched resolutions, including missing on
both sides. **1**: at least one difference; even a route-only change counts.
**2**: invalid input or usage error. A no-change report is not a completeness
check: inspect the unchanged_missing rows if coverage matters.

## Supply two catalogs

~~~json
{
  "before": {
    "fr": {"fallback": [], "messages": {"ack": "OK"}},
    "fr-CA": {"fallback": ["fr"], "messages": {"ack": "OK"}}
  },
  "after": {
    "fr": {"fallback": [], "messages": {"ack": "OK"}},
    "fr-CA": {"fallback": ["fr"], "messages": {}}
  },
  "watch": {"locales": ["fr-CA"], "keys": ["ack"]}
}
~~~

- Locale and key IDs are case-sensitive ASCII labels, not automatically
  normalized language tags. Every fallback names a node in its own snapshot.
- Check the requested locale first, then visit each explicit fallback
  and its parents depth-first, in list order. A present empty string wins.
- A locale absent on one side is missing on that side. A watched locale
  absent on both sides is an input error; a key may be absent on both.
- For the watched Cartesian product, the report includes before/after
  paths. The last locale is the supplier. Classifications give wording
  change priority over supplier change, then route-only change. Reports
  print identifiers, not message text. Identifiers may still be sensitive.
- Limit: 256 KiB UTF-8 JSON, 32 locales and 128 keys per locale in each
  snapshot, 16 watched locales, 64 watched keys. Use a regular file (not
  a final symlink) or stdin. Cycles, unknown fields and duplicate keys fail.

This is a plain-string, explicit-graph audit. It does not discover framework
settings, interpolate or pluralize, prove that translations are correct,
call any service or rewrite catalogs.

## Verify

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B scripts/check_release.py
git diff --check HEAD
~~~

[Architecture and limitations](docs/architecture.md) · [Related work](docs/related-work.md) ·
[Agent handoff](AGENTS.md) · [Provenance](NOTICE.md) · [MIT](LICENSE)
