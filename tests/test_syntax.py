"""Parser tests built from the examples in SYNTAX.md."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_spec = importlib.util.spec_from_file_location("validate_syntax", SCRIPTS / "validate-syntax.py")
validate_syntax = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = validate_syntax
_spec.loader.exec_module(validate_syntax)

VALID = [
    "Banksia.ericifolia",
    "Banksia.integrifolia:subsp.integrifolia",
    "Banksia.spinulosa:var.cunninghamii",
    "Banksia.marginata:form.prostrata",
    "Banksia[ericifolia|spinulosa]",
    "Banksia[ericifolia|spinulosa](Giant Candles)",
    "Banksia[ericifolia|spinulosa](Giant Candles){Giant Candles Banksia}",
    "Banksia.serrata{Saw Banksia}",
    "Banksia.spinulosa(Birthday Candles){Hairpin Banksia}",
    "Banksia[](Birthday Candles)",
    "Banksia[](Birthday Candles){Hairpin Banksia}",
    "Grevillea[rosmarinifolia|[juniperina|thelemanniana]]",
    "Grevillea[rosmarinifolia|[juniperina|thelemanniana]](Example Cultivar){Example Grevillea}",
    "Grevillea[[juniperina|thelemanniana]|rosmarinifolia]",
    "Grevillea[rosmarinifolia|(Example Cultivar)]",
    "Grevillea[(Little Jessie)](Flame 'n Beauty)",
    "Grevillea[victoriae|?](Border Red)",
    "Grevillea[banksii:form.white|bipinnatifida](Superb)",
]

INVALID = [
    "Banksia.",
    "Banksia[]",
    "Banksia[ericifolia|]",
    "Banksia[ericifolia|spinulosa",
    "Banksia.spinulosa){Birthday Candles}",
    "Banksia.spinulosa{Hairpin Banksia}(Birthday Candles)",
    "Banksia.spinulosa:forma.prostrata",
    "Banksia.ericifolia|spinulosa(Giant Candles)",
    "Banksia.integrifolia.subsp.integrifolia",
    "Grevillea[(Little Jessie)]",
    "Grevillea[rosmarinifolia|[]](Example Cultivar)",
    "Grevillea[rosmarinifolia|[(Little Jessie)]](Example Cultivar)",
    "Banksia ericifolia",
]

NOT_CANONICAL = [
    "Banksia [ ericifolia | spinulosa ] ( Giant Candles ) { Giant Candles Banksia }",
    "Banksia.integrifolia:subsp.*",
    "Grevillea[banksii:form.white|bipinnatifida](Superb){Grevillea}",
    "Banksia[?](Birthday Candles)",
]


class SyntaxExamplesTest(unittest.TestCase):
    def test_valid_examples(self) -> None:
        for record in VALID:
            with self.subTest(record=record):
                self.assertEqual(validate_syntax.validate_record(record), [])

    def test_invalid_examples(self) -> None:
        for record in INVALID:
            with self.subTest(record=record):
                problems = validate_syntax.validate_record(record)
                self.assertTrue(problems and problems[0].startswith("syntax error"), problems)

    def test_non_canonical_examples(self) -> None:
        for record in NOT_CANONICAL:
            with self.subTest(record=record):
                self.assertNotEqual(validate_syntax.validate_record(record), [])

    def test_genus_must_match_file(self) -> None:
        self.assertEqual(validate_syntax.validate_record("Banksia.serrata", "Banksia"), [])
        self.assertNotEqual(validate_syntax.validate_record("Banksia.serrata", "Hakea"), [])


if __name__ == "__main__":
    unittest.main()
