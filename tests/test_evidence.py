"""Synthetic receipt tests. No real credentials, identities or evidence."""
import tempfile
import unittest
from pathlib import Path

from tools import evidence as ev


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = dict(kind="source", id="example", revision=1,
                           locator="https://example.invalid/", captured_sha256="0" * 64)
        self.claim = dict(kind="claim", id="example", revision=1)
        self.edge = dict(kind="dependency", id="binding", revision=1, relation="support",
                         claim=ev.ref(self.claim), basis=ev.ref(self.source))
        ev.append(self.root, {ev.record_path(row): ev.encode(row)
                              for row in (self.source, self.claim, self.edge)})
        self.first = self.manifest("synthetic-a", "01")
        self.second = self.manifest("synthetic-b", "02")

    def manifest(self, name, hour):
        time = f"2026-01-01T{hour}:00:00Z"
        event = dict(event="direct-inspection", execution=name, capture=name,
                     retrieved_at=time, source=ev.ref(self.source),
                     locator=self.source["locator"], sha256=self.source["captured_sha256"])
        binding = dict(capture=name, checks=dict.fromkeys(ev.CHECKS, "pass"),
                       outcome="supports", reasoning="fixture",
                       dependency_sha256=ev.digest(ev.encode(self.edge)),
                       source_sha256=ev.digest(ev.encode(self.source)))
        decision = dict(claim_sha256=ev.digest(ev.encode(self.claim)),
                        bindings={"binding": binding}, conclusion="supported",
                        challenge=dict(method="fixture", results="fixture", targeted=True),
                        reasoning="fixture", limitations=["fixture"])
        return dict(execution=name, agent="codex", model="synthetic", harness="synthetic",
                    started=time, completed=time, events=[event], decisions={"example": decision})

    def test_idempotent_and_immutable(self):
        ev.prepare(self.root, self.first, self.second)
        ev.prepare(self.root, self.first, self.second)
        self.second["decisions"]["example"]["reasoning"] = "later"
        with self.assertRaisesRegex(ValueError, "immutable"):
            ev.prepare(self.root, self.first, self.second)

    def test_not_fresh(self):
        with self.assertRaisesRegex(ValueError, "separate"):
            ev.prepare(self.root, self.first, self.first)
        with self.assertRaisesRegex(ValueError, "separate"):
            ev.prepare(self.root, self.second, self.first)

    def test_receipt(self):
        self.first["events"][0]["sha256"] = "1" * 64
        with self.assertRaisesRegex(ValueError, "receipt"):
            ev.prepare(self.root, self.first, self.second)

    def test_changed_source(self):
        (self.root / ev.record_path(self.source)).write_bytes(ev.encode(dict(self.source, title="new")))
        with self.assertRaisesRegex(ValueError, "changed dependency"):
            ev.prepare(self.root, self.first, self.second)

    def test_failures_are_not_approvals(self):
        decision = self.second["decisions"]["example"]
        decision["conclusion"] = "rejected"
        with self.assertRaisesRegex(ValueError, "withhold"):
            ev.prepare(self.root, self.first, self.second)
        decision["conclusion"] = "supported"
        decision["bindings"]["binding"]["checks"]["integrity"] = "fail"
        with self.assertRaisesRegex(ValueError, "failed"):
            ev.prepare(self.root, self.first, self.second)
        self.assertFalse((self.root / "sces/records/disposition").exists())
