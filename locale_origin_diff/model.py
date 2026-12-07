"""Validate bounded manifests and compare effective values without printing them."""

from dataclasses import dataclass
import json
import re
from typing import Literal, TypedDict, cast

MAX_BYTES = 262_144
LOCALE = re.compile(r"[A-Za-z][A-Za-z0-9-]{0,31}")
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
type Kind = Literal[
    "newly_missing", "newly_resolved", "text_changed", "origin_changed",
    "route_changed", "unchanged", "unchanged_missing",
]
KINDS: tuple[Kind, ...] = (
    "newly_missing", "newly_resolved", "text_changed", "origin_changed",
    "route_changed", "unchanged", "unchanged_missing",
)


class ManifestError(ValueError):
    """Invalid manifest. Input values are not included in diagnostics."""


class Row(TypedDict):
    locale: str
    key: str
    kind: Kind
    before_route: list[str] | None
    after_route: list[str] | None


class Report(TypedDict):
    schema_version: Literal[1]
    changed: bool
    counts: dict[Kind, int]
    rows: list[Row]


@dataclass(frozen=True)
class _Locale:
    fallbacks: tuple[str, ...]
    messages: dict[str, str]


type Catalog = dict[str, _Locale]
type Resolved = tuple[str, tuple[str, ...]]


def _strict_object(items: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for name, value in items:
        if name in result:
            raise ManifestError("duplicate JSON key")
        result[name] = value
    return result


def _obj(raw: object, keys: set[str], where: str) -> dict[str, object]:
    if not isinstance(raw, dict) or raw.keys() != keys:
        raise ManifestError(f"{where} requires exactly: {', '.join(sorted(keys))}")
    return cast(dict[str, object], raw)


def _name(raw: object, shape: re.Pattern[str], where: str) -> str:
    if not isinstance(raw, str) or shape.fullmatch(raw) is None:
        raise ManifestError(f"{where} contains an invalid identifier")
    return raw


def _list(raw: object, shape: re.Pattern[str], minimum: int, maximum: int,
          where: str) -> tuple[str, ...]:
    if not isinstance(raw, list) or not minimum <= len(raw) <= maximum:
        raise ManifestError(f"{where} requires {minimum} to {maximum} identifiers")
    names = tuple(_name(x, shape, where) for x in raw)
    if len(set(names)) != len(names):
        raise ManifestError(f"{where} contains a repeated identifier")
    return names


def _catalog(raw: object, where: str) -> Catalog:
    if not isinstance(raw, dict) or len(raw) > 32:
        raise ManifestError(f"{where} requires a catalog with at most 32 locales")
    result: Catalog = {}
    for label, record in raw.items():
        name = _name(label, LOCALE, where)
        node = _obj(record, {"fallback", "messages"}, where + " locale")
        fallbacks = _list(node["fallback"], LOCALE, 0, 31, where + " fallback")
        source = node["messages"]
        if not isinstance(source, dict) or len(source) > 128:
            raise ManifestError(f"{where} messages requires at most 128 keys")
        messages = {}
        for key, text in source.items():
            key = _name(key, KEY, where + " messages")
            if (not isinstance(text, str) or len(text) > 2048
                    or any(0xD800 <= ord(c) <= 0xDFFF for c in text)):
                raise ManifestError(f"{where} message must be a Unicode string up to 2048 characters")
            messages[key] = text
        result[name] = _Locale(fallbacks, messages)

    visiting: set[str] = set()
    finished: set[str] = set()

    def validate(name: str) -> None:
        if name in finished:
            return
        if name in visiting:
            raise ManifestError(f"{where} fallback graph contains a cycle")
        if name not in result:
            raise ManifestError(f"{where} fallback references an undeclared locale")
        visiting.add(name)
        for parent in result[name].fallbacks:
            validate(parent)
        visiting.remove(name)
        finished.add(name)

    for name in result:
        validate(name)
    return result


def _routes(catalog: Catalog, locale: str) -> list[tuple[str, ...]]:
    """First visit in recursive, left-to-right order wins each node's route."""
    paths: list[tuple[str, ...]] = []
    visited: set[str] = set()

    def traverse(path: tuple[str, ...]) -> None:
        name = path[-1]
        if name in visited:
            return
        visited.add(name)
        paths.append(path)
        for parent in catalog[name].fallbacks:
            traverse((*path, parent))

    if locale in catalog:
        traverse((locale,))
    return paths


def _resolve(catalog: Catalog, paths: list[tuple[str, ...]], key: str) -> Resolved | None:
    for path in paths:
        messages = catalog[path[-1]].messages
        if key in messages:
            return messages[key], path
    return None


def _classify(before: Resolved | None, after: Resolved | None) -> Kind:
    if before is None:
        return "unchanged_missing" if after is None else "newly_resolved"
    if after is None:
        return "newly_missing"
    if before[0] != after[0]:
        return "text_changed"
    if before[1][-1] != after[1][-1]:
        return "origin_changed"
    if before[1] != after[1]:
        return "route_changed"
    return "unchanged"


def audit(raw: bytes) -> Report:
    """Compare all watched locale/key pairs, with text-free evidence routes."""
    if len(raw) > MAX_BYTES:
        raise ManifestError(f"manifest exceeds {MAX_BYTES} bytes")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object)
    except ManifestError:
        raise
    except (ValueError, RecursionError):
        raise ManifestError("expected a UTF-8 JSON object") from None
    root = _obj(data, {"before", "after", "watch"}, "manifest")
    before = _catalog(root["before"], "before")
    after = _catalog(root["after"], "after")
    watch = _obj(root["watch"], {"locales", "keys"}, "watch")
    locales = _list(watch["locales"], LOCALE, 1, 16, "watched locales")
    keys = _list(watch["keys"], KEY, 1, 64, "watched keys")
    if not set(locales) <= (before.keys() | after.keys()):
        raise ManifestError("a watched locale is absent from both catalogs")
    counts = dict.fromkeys(KINDS, 0)
    rows: list[Row] = []
    for locale in sorted(locales):
        old_paths, new_paths = _routes(before, locale), _routes(after, locale)
        for key in sorted(keys):
            old, new = _resolve(before, old_paths, key), _resolve(after, new_paths, key)
            kind = _classify(old, new)
            counts[kind] += 1
            rows.append({
                "locale": locale, "key": key, "kind": kind,
                "before_route": list(old[1]) if old is not None else None,
                "after_route": list(new[1]) if new is not None else None,
            })
    changed = any(counts[k] for k in KINDS if k not in ("unchanged", "unchanged_missing"))
    return {"schema_version": 1, "changed": changed, "counts": counts, "rows": rows}
