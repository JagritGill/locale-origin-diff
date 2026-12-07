# Agent handoff: locale-origin-diff

Explain effective localization fallback changes before merging catalog edits.
Do not make it a loader for arbitrary repository paths, formatter or editor.

- [Model](locale_origin_diff/model.py): bounded validation, ordered lookup,
  exclusive change classification, stable v1 results.
- [CLI](locale_origin_diff/__main__.py): bounded regular file or stdin, never
  message text in results.
- [Architecture](docs/architecture.md), [examples](examples/changed.json),
  [model tests](tests/test_model.py), [CLI tests](tests/test_cli.py).
- [Release check](scripts/check_release.py): deliberate public path allowlist.

Verified from the checkout on Python 3.13.5/3.15.0, no installation:
~~~sh
python3 --version
python3 -B -m locale_origin_diff examples/changed.json
python3 -B -m locale_origin_diff --json examples/unchanged.json
python3 -B -m unittest discover -s tests -v
python3 -B scripts/check_release.py
git diff --check HEAD
~~~
The first CLI example intentionally exits 1; the second exits 0.
Tests, whitespace, syntax and source inventory were verified; no full lint
or static typechecker is configured.

Preserve left-to-right depth-first fallback, local presence including an
empty string, cycle rejection and the classification priority. Do not
conflate missing on both sides with a coverage pass. Keep example data
synthetic, don't leak values, and don't add network reads, filesystem
writes, implicit framework behavior, or execution integrations. Update
[README](README.md) and independent fixtures when changing the contract.
