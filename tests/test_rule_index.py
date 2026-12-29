"""The constraint engine's rule indexes must behave exactly like scanning the list.

2.20.1 replaced whole-list scans of CONSTRAINT_RULES with indexes. Rules fire in list
order and each one can arm or disarm later ones, so a slip here would not crash: it
would quietly change what every seed produces. Each test compares the engine with the
plain scan it replaced, on states random enough to fire many rules at once.
"""
from __future__ import annotations

import random
import unittest

from data.constraints import CONSTRAINT_RULES
from nodes.identity_forge import _firing_rules, _live_exclusions, _requirement_pins

_VALUES: dict[str, list[str]] = {}
for _rule in CONSTRAINT_RULES:
    _VALUES.setdefault(_rule["field"], []).append(_rule["value"])
_TARGETS = sorted({r.get("excludes_field") or r["requires_field"] for r in CONSTRAINT_RULES})


def _applies(rule, resolved, presentation):
    return (resolved.get(rule["field"]) == rule["value"]
            and (presentation == "Masculine" or not rule.get("presentation_gated")))


def _state(rng):
    return {field: rng.choice(values) for field, values in _VALUES.items()
            if rng.random() < 0.8}


class RuleIndexTests(unittest.TestCase):
    def test_a_pass_fires_the_same_rules_in_the_same_order(self):
        def scan(resolved, presentation):
            for rule in CONSTRAINT_RULES:
                if _applies(rule, resolved, presentation):
                    yield rule

        def fired(walk, seed, presentation):
            """Every rule fired, while editing the state mid-pass as the engine does."""
            rng = random.Random(seed)
            resolved, seen = _state(rng), []
            for rule in walk(resolved, presentation):
                seen.append(CONSTRAINT_RULES.index(rule))
                if rng.random() < 0.3:
                    # An undo is the hard case: it re-arms a rule already queued.
                    field = rng.choice(list(_VALUES))
                    before = resolved.get(field)
                    resolved[field] = rng.choice(_VALUES[field])
                    if before and rng.random() < 0.3:
                        resolved[field] = before
                elif rng.random() < 0.1:
                    resolved.pop(rule["field"], None)
            return seen

        longest = 0
        for seed in range(150):
            for presentation in ("Masculine", "Feminine"):
                expected = fired(scan, seed, presentation)
                self.assertEqual(fired(_firing_rules, seed, presentation), expected,
                                 f"seed {seed} {presentation}")
                longest = max(longest, len(expected))
        self.assertGreater(longest, 50, "the states fire too few rules to prove anything")

    def test_the_bans_and_pins_on_a_field_match_a_scan(self):
        rng = random.Random(0)
        for case in range(40):
            resolved, presentation = _state(rng), rng.choice(("Masculine", "Any"))
            live = [r for r in CONSTRAINT_RULES if _applies(r, resolved, presentation)]
            for field in _TARGETS:
                banned = {v for r in live if r.get("excludes_field") == field
                          for v in r["excludes_values"]}
                self.assertEqual(_live_exclusions(field, resolved, presentation), banned,
                                 f"case {case} {field}")
                self.assertEqual(_requirement_pins(field, resolved, presentation),
                                 any(r.get("requires_field") == field for r in live),
                                 f"case {case} {field}")


if __name__ == "__main__":
    unittest.main()
