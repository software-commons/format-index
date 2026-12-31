import json
import unittest
from hashlib import sha256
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

    def test_interpretation_pins(self):
        standard = "2db0a594e7dbc50c62659c9e306e9c2e3c48a0da"
        reader = "a86b40ced8a6c064b47033a14bcfcbd16f16a35f"
        instructions = Path("AGENTS.md").read_text(encoding="utf8")
        self.assertEqual(instructions.count("# Interpretation supplement"), 1)
        self.assertIn(
            "# Interpretation supplement\n\n"
            "Append the following instructions to the adopted SCES template after verifying all pins.\n\n"
            "This index adopts SCIRS-2.0, the evidence supplement and Software Commons interpretation "
            f"contract 1.0 at organization commit `{standard}`. Apply the action review protocol and complete "
            "an operation brief before claiming qualification. Preserve typed unknowns, scope, explanations, "
            "evidence and independently versioned rule definitions. Verify the exact SCES and interpretation "
            "checks against the same review candidate. Retain previous artifacts for replay.\n",
            instructions,
        )
        scope = Path("research/scope.md").read_text(encoding="utf8")
        self.assertIn(f"{standard} pin Commons Engine 1.1.1 {reader}.", " ".join(scope.split()))
        client = Path("client/README.md").read_text(encoding="utf8")
        self.assertIn(f"`{reader}`", client)
        self.assertIn(f"`{standard}`", client)

        selection = json.loads(Path("sces/publication.json").read_bytes())
        self.assertEqual(selection["release"], "fi-1-0-0")
        report = Path("sces/releases/fi-1-0-0/qualification.json").read_bytes()
        digest = sha256(report).hexdigest()
        self.assertEqual(digest, "31e67f1f43244354a6ebcc2e826c865a10ac860f456abd34b5cc504f2636a0fb")
        generator = Path("tools/project.py").read_text(encoding="utf8")
        self.assertIn(f'STANDARD = "{standard}"', generator.splitlines())
        caller = Path(".github/workflows/knowledge-ci.yml").read_text(encoding="utf8")
        self.assertEqual(caller.partition("\njobs:\n")[2], (
            "  qualification:\n"
            f"    uses: software-commons/.github/.github/workflows/knowledge.yml@{standard}\n"
            "    with:\n"
            f'      standard: "{standard}"\n'
            f'      report-sha256: "{digest}"\n'
        ))
        domain = Path(".github/workflows/domain.yml").read_text(encoding="utf8")
        self.assertEqual([line for line in domain.splitlines() if "commons-engine" in line], [
            "          python -m pip install --no-deps --no-build-isolation "
            f"git+https://github.com/software-commons/commons-engine.git@{reader}"
        ])
