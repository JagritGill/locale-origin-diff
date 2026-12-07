import itertools
import json
import unittest

from locale_origin_diff import ManifestError, audit


def node(parents=(), messages=None):
    return {"fallback": list(parents), "messages": {} if messages is None else messages}


def run(before, after, locales=("A",), keys=("k",)):
    body = {"before": before, "after": after, "watch": {"locales": locales, "keys": keys}}
    return audit(json.dumps(body).encode())


def oracle(catalog, root, key):
    # Enumerate every successful path (including repeated diamond traversals).
    routes = []
    stack = [[root]] if root in catalog else []
    while stack:
        path = stack.pop()
        entry = catalog[path[-1]]
        if key in entry["messages"]:
            routes.append((entry["messages"][key], path))
        stack.extend(path + [n] for n in reversed(entry["fallback"]))
    return routes[0] if routes else (None, None)


class ModelTest(unittest.TestCase):
    def test_6400_before_after_models_against_path_oracle(self):
        graphs = itertools.product(((), ("B",), ("C",), ("B", "C"), ("C", "B")),
                                   ((), ("C",)))
        options = []
        for a, b in graphs:
            for mask in range(8):
                catalog = {
                    name: node(parents, {"k": ""} if mask & (1 << i) else {})
                    for i, (name, parents) in enumerate(zip("ABC", [a, b, ()], strict=True))
                }
                options.append((catalog, oracle(catalog, "A", "k")[1]))
        checked = 0
        for (before, old), (after, new) in itertools.product(options, repeat=2):
            report = run(before, after)
            row = report["rows"][0]
            self.assertEqual((row["before_route"], row["after_route"]), (old, new))
            if old == new:
                expected = "unchanged_missing" if old is None else "unchanged"
            elif old is None:
                expected = "newly_resolved"
            elif new is None:
                expected = "newly_missing"
            elif old[-1] == new[-1]:
                expected = "route_changed"
            else:
                expected = "origin_changed"
            self.assertEqual(row["kind"], expected)
            self.assertEqual(report["changed"], not expected.startswith("unchanged"))
            checked += 1
        self.assertEqual(checked, 6400)

    def test_words_win_priority_and_keep_both_routes(self):
        a = {"A": node(("B",)), "B": node((), {"k": "x"})}
        b = {"A": node((), {"k": "y"})}
        result = run(a, b)
        self.assertEqual(result["counts"]["text_changed"], 1)
        self.assertEqual(result["rows"], [
            {"locale": "A", "key": "k", "kind": "text_changed",
             "before_route": ["A", "B"], "after_route": ["A"]}
        ])

    def test_deep_parent_wins_before_next_sibling(self):
        data = {"A": node(("B", "C")), "B": node(("D",)), "C": node((), {"k": "x"}),
                "D": node((), {"k": ""})}
        self.assertEqual(run(data, data)["rows"][0]["before_route"], ["A", "B", "D"])

    def test_deleted_locale_vs_intentionally_empty_value(self):
        result = run({"A": node((), {"k": ""})}, {})
        self.assertEqual(result["rows"][0]["kind"], "newly_missing")

    def test_order_ids_and_strings_are_exact(self):
        a = {"A": node((), {"k": "e\u0301", "K": "x"})}
        b = {"A": node((), {"K": "x", "k": "é"})}
        self.assertEqual([x["kind"] for x in run(a, b, keys=("k", "K"))["rows"]],
                         ["unchanged", "text_changed"])

    def test_schema_rejects_dangling_cycle_and_typo(self):
        for bad in (
            {"A": node(("B",))},
            {"A": node(("A",))},
            {"A": node(), "B": node(("C",)), "C": node(("B",))},
            {"A": node(("B", "B")), "B": node()},
            {"A": node((), {"k": None})},
            {"A": node((), {"k": "\ud800"})},
            {"A": node((), {"bad key": "x"})},
            {"A": {"fallback": [], "messages": {}, "optional": False}},
        ):
            with self.subTest(bad=bad), self.assertRaises(ManifestError):
                run(bad, {"A": node()})
        with self.assertRaisesRegex(ManifestError, "absent from both"):
            run({"A": node()}, {}, locales=("a",))

    def test_duplicate_keys_bad_json_and_limits(self):
        for bad in (
            b"\xff", b"{}", b'{"before":{},"before":{}}',
            b'{"before":{"A":{"fallback":[],"messages":{"k":"","k":"x"}}}}',
            b" " * 262_145, b"[" * 6000 + b"]" * 6000,
        ):
            with self.assertRaises(ManifestError):
                audit(bad)
        with self.assertRaises(ManifestError):
            run({"A": node()}, {}, keys=("k", "k"))
        with self.assertRaises(ManifestError):
            run({"A": node()}, {}, keys=tuple(str(i) for i in range(65)))
