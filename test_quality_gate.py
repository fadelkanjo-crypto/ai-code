import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from quality_gate import choose, main
from quality_review import review
from build_fullstack import compile_service

BASE = Path(__file__).parent / "examples" / "service.aic"
PROPOSALS = sorted(BASE.with_name("quality").glob("*.aic"))
TARGET = "موضوع الطلب المختصر"

class QualityGateTests(unittest.TestCase):
    def test_fixture_outcomes(self):
        baseline = BASE.read_bytes()
        built, report = choose(BASE, PROPOSALS, TARGET)
        self.assertEqual(BASE.read_bytes(), baseline)
        self.assertIn(TARGET, built)
        self.assertEqual((0, 1), (report["baseline_score"], report["selected_score"]))
        self.assertEqual(["invalid_proposal", "protected_labels_changed",
                          "no_strict_improvement", "accepted_local"],
                         [x["result"] for x in report["attempts"]])
        self.assertNotIn(TARGET, str(report))

    def test_winning_tie_retains_previous(self):
        built, report = choose(BASE, PROPOSALS, "عنوان الطلب")
        self.assertIsNone(built)
        self.assertEqual("retained_baseline", report["status"])

    def test_cap(self):
        with self.assertRaises(ValueError):
            choose(BASE, PROPOSALS + PROPOSALS, TARGET)

    def test_policy_failure_retains_previous(self):
        with patch("quality_gate.review", side_effect=[True, False]):
            built, report = choose(BASE, PROPOSALS[-1:], TARGET)
        self.assertIsNone(built)
        self.assertEqual("policy_failed", report["attempts"][0]["result"])

    def test_mismatched_rendering_rejected_by_real_reviewer(self):
        self.assertFalse(review(compile_service(BASE.read_text()), TARGET))

    def test_cli_leaves_output_absent_without_winner(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "not-selected.py"
            args = ["quality_gate", str(BASE), str(PROPOSALS[0]), "--target-field", TARGET, "--output", str(output)]
            with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, main())
                self.assertFalse(output.exists())
                output.write_text("protected")
                self.assertEqual(2, main())
                self.assertEqual("protected", output.read_text())
