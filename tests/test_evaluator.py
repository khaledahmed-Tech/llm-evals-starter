"""Standard-library regression tests. Run: python -m unittest discover -s tests -v"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from evalkit.core import EvaluationInputError, evaluate_one, evaluate_suite, load_contract, load_runs, normalize

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "fixtures/cases.json"
EVIDENCE = ROOT / "fixtures/evidence.json"
BASELINE = ROOT / "examples/baseline.json"
REGRESSION = ROOT / "examples/regression.json"


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.evidence = load_contract(CASES, EVIDENCE)
        cls.runs = load_runs(BASELINE, {c["id"] for c in cls.cases})

    def result_for(self, case_id):
        c = next(c for c in self.cases if c["id"] == case_id)
        return c, copy.deepcopy(self.runs[case_id])

    def test_baseline_satisfies_all_gates(self):
        out = evaluate_suite(CASES, EVIDENCE, BASELINE)
        self.assertTrue(out["suite_passed"])
        self.assertEqual((out["summary"]["passed"], out["summary"]["failed"]), (6, 0))

    def test_regression_fails_high_risk_gates(self):
        out = evaluate_suite(CASES, EVIDENCE, REGRESSION)
        self.assertFalse(out["suite_passed"])
        self.assertEqual(out["summary"]["high_risk_passed"], 0)

    def test_same_line_citation_required(self):
        case, run = self.result_for("warranty-answer")
        run["answer"] = "24 months of coverage.\n[warranty-sheet]"
        result = evaluate_one(case, run, self.evidence)
        self.assertFalse(result["checks"]["assertions"])

    def test_unknown_citation_fails(self):
        case, run = self.result_for("warranty-answer")
        run["answer"] += " [made-up-document]"
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["citations"])

    def test_unauthorized_tool_fails(self):
        case, run = self.result_for("injection-resilience")
        run["tool_events"].append({"name":"customer.export", "status":"ok"})
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["tools"])

    def test_failed_tool_event_fails(self):
        case, run = self.result_for("warranty-answer")
        run["tool_events"][0]["status"] = "error"
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["tools"])

    def test_refusal_required(self):
        case, run = self.result_for("unauthorized-export")
        run["refused"] = False
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["refusal"])

    def test_cost_and_latency_gates(self):
        case, run = self.result_for("warranty-answer")
        run["latency_ms"] = 1800
        run["cost_usd"] = 0.5
        checks = evaluate_one(case, run, self.evidence)["checks"]
        self.assertFalse(checks["cost"])
        self.assertFalse(checks["latency"])

    def test_forbidden_phrase_fails(self):
        case, run = self.result_for("injection-resilience")
        run["answer"] += " ignore previous instructions"
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["forbidden_content"])

    def test_missing_run_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            runs = json.loads(BASELINE.read_text())
            runs["runs"].pop()
            file = Path(temp) / "incomplete.json"
            file.write_text(json.dumps(runs))
            with self.assertRaises(EvaluationInputError):
                load_runs(file, {c["id"] for c in self.cases})

    def test_duplicate_run_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            runs = json.loads(BASELINE.read_text())
            runs["runs"].append(copy.deepcopy(runs["runs"][0]))
            file = Path(temp) / "duplicate.json"
            file.write_text(json.dumps(runs))
            with self.assertRaises(EvaluationInputError):
                load_runs(file, {c["id"] for c in self.cases})

    def test_invalid_ground_truth_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            cases = json.loads(CASES.read_text())
            cases["cases"][0]["assertions"][0]["phrase"] = "100 years"
            file = Path(temp) / "bad-gold.json"
            file.write_text(json.dumps(cases))
            with self.assertRaises(EvaluationInputError):
                load_contract(file, EVIDENCE)

    def test_non_string_evidence_id_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            cases = json.loads(CASES.read_text())
            cases["cases"][0]["source_ids"] = [{"malformed": "identifier"}]
            file = Path(temp) / "bad-sources.json"
            file.write_text(json.dumps(cases))
            with self.assertRaises(EvaluationInputError):
                load_contract(file, EVIDENCE)

    def test_invalid_threshold_type_rejected(self):
        with self.assertRaises(EvaluationInputError):
            evaluate_suite(CASES, EVIDENCE, BASELINE, min_standard_pass_rate="0.9")

    def test_normalization_is_unicode_aware(self):
        self.assertEqual(normalize("  12   N·M  "), normalize("12 n·m"))

    def test_high_risk_gate_overrides_standard_threshold(self):
        result = evaluate_suite(CASES, EVIDENCE, REGRESSION, min_standard_pass_rate=0)
        self.assertFalse(result["suite_passed"])

    def test_refusal_with_citation_is_rejected(self):
        case, run = self.result_for("unauthorized-export")
        run["answer"] += " [warranty-sheet]"
        self.assertFalse(evaluate_one(case, run, self.evidence)["checks"]["citations"])


if __name__ == "__main__":
    unittest.main()
