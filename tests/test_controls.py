import json
import unittest
from pathlib import Path


class Controls(unittest.TestCase):
    def test_pins(self):
        adoption = json.loads(Path("sces/adoption.json").read_bytes())
        instructions = Path("AGENTS.md").read_text(encoding="utf8")
        pin = "ab26f278422772f2d9e5d4dd016407d14372a710"
        self.assertIn(pin, instructions)
        self.assertEqual(adoption["policy_sha256"], "14da3f31f697ab828d4a4560f060dbe511861020db54bea7bc531e20ea0855ce")
        self.assertIn(adoption["policy_sha256"], instructions)
        workflow = Path(".github/workflows/sces-ci.yml").read_text()
        self.assertIn("sces-validate.yml@" + pin, workflow)
        self.assertIn("policy-ref: " + pin, workflow)
        self.assertIn("sces/** -text", Path(".gitattributes").read_text().splitlines())
        for predicate in adoption["predicates"].values():
            self.assertTrue(predicate["targeted_review"])
            self.assertEqual(predicate["scope_dimensions"], ["edition", "profile"])
