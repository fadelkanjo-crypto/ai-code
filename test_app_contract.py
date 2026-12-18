import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from app_contract import read_brief, run

ROOT = Path(__file__).parent / "examples"
FIXTURE = ROOT / "contract" / "confirmed-brief.json"
PROPOSALS = sorted((ROOT / "quality").glob("*.aic"))
BASELINE = ROOT / "service.aic"

class AppContractTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "winner.py"
        self.brief = self.out.with_suffix(".json")
        self.doc, self.digest = read_brief(FIXTURE)

    def execute(self, approval, doc=None):
        self.brief.write_text(json.dumps(doc if doc is not None else self.doc))
        result = run(self.brief, approval, BASELINE, PROPOSALS, self.out)
        return result

    def test_confirmed_output_hash_and_feedback(self):
        result = self.execute(self.digest)
        self.assertEqual(result["status"], "selected")
        self.assertEqual(result["artifact_sha256"],hashlib.sha256(self.out.read_bytes()).hexdigest())
        self.assertEqual(result["brief_sha256"],self.digest)
        self.assertTrue(all(x["next_action"] for x in result["attempts"]))
        self.assertEqual(result["deployment"],"not_performed")

    def test_unconfirmed_refuses_to_build(self):
        self.assertEqual(self.execute("")["status"],"confirmation_required")
        self.assertFalse(self.out.exists())

    def test_ambiguity_blocks_even_matching_hash(self):
        self.doc["open_questions"]=["Which field?"]
        self.brief.write_text(json.dumps(self.doc))
        _, digest = read_brief(self.brief)
        self.assertEqual(self.execute(digest)["status"],"clarification_required")
        self.assertFalse(self.out.exists())

    def test_edited_requirement_requires_reconfirmation(self):
        self.doc["requirements"]["field_label"]="تعديل غير مؤكد"
        self.assertEqual(self.execute(self.digest)["status"],"confirmation_required")
        self.assertFalse(self.out.exists())

    def test_deployment_scope_refused(self):
        self.doc["requirements"]["deployment"]="allowed"
        with self.assertRaises(ValueError):
            self.execute(self.digest)
        self.assertFalse(self.out.exists())

    def test_duplicate_keys_refused(self):
        payload=FIXTURE.read_text().replace('"schema":','"schema":"shadow","schema":')
        self.brief.write_text(payload)
        with self.assertRaises(ValueError):
            read_brief(self.brief)
