# Architecture

[model.py](../locale_origin_diff/model.py) decodes a bounded manifest into
two plain catalog maps, validates every fallback graph before any query,
then produces a stable report. [The CLI](../locale_origin_diff/__main__.py)
adds file/stdin handling and text/JSON rendering; the model never uses the
filesystem or network. The only runtime dependency is Python.

## Rules and invariants

Depth-first search orders each visited locale according to its first
appearance from the request. In a diamond, a shared node can be reached
by several routes, but a second visit cannot change whether a key exists at
that node, so only the first visit and route are needed. Cycles in an
unwatched part of the graph are still errors. No automatic parent locale
is assumed. Lookup tests presence rather than truthiness.

The model builds the ordered route list once per watched locale, then
checks all watched keys against each list.
Graph validation is linear in nodes/edges; each traversal is linear in
the same terms before copying small path witnesses. Lookups are linear
in the number of reachable locales per key. This favors readable,
reproducible evidence over a large-catalog optimization.

JSON v1 has one ordered row per locale/key pair. A null route means
unresolved. Non-null routes start at the queried locale and end at the
supplier. Classifications are exclusive; a text difference takes
priority over a supplier/path difference but both routes still show.
Plain code-point equality means canonically equivalent Unicode forms
can count as different. No rendered-text comparison or framework parity
is implied. Use synthetic fixtures publicly; identifiers can be sensitive
even though text is not echoed.
