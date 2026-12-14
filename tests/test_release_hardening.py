"""Additional input-integrity and local CLI regression coverage."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evalkit.__main__ import main
from evalkit.core import EvaluationInputError, evaluate_suite, read_json

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / 'fixtures/cases.json'
EVIDENCE = ROOT / 'fixtures/evidence.json'
BASELINE = ROOT / 'examples/baseline.json'
REGRESSION = ROOT / 'examples/regression.json'


class ReleaseHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, value):
        path = self.root / name
        path.write_text(value, encoding='utf-8')
        return path

    def cli(self, runs=BASELINE, report=None):
        args = ['evaluate', '--cases', str(CASES), '--evidence', str(EVIDENCE), '--runs', str(runs)]
        if report is not None:
            args += ['--report', str(report)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(args)

    def test_duplicate_json_members_rejected(self):
        p = self.write('duplicate.json', '{"run": {"refused": true, "refused": false}}')
        with self.assertRaises(EvaluationInputError):
            read_json(p)

    def test_nonstandard_numeric_constants_rejected(self):
        for value in ('NaN', 'Infinity', '-Infinity', '1e999'):
            with self.subTest(value=value):
                p = self.write('numeric.json', '{"value": ' + value + '}')
                with self.assertRaises(EvaluationInputError):
                    read_json(p)

    def test_malformed_json_cli_returns_one(self):
        self.assertEqual(self.cli(self.write('broken.json', '{')), 1)

    def test_unsupported_or_missing_schema_version(self):
        for version in ('99', None):
            cases = json.loads(CASES.read_text(encoding='utf-8'))
            if version is None:
                cases.pop('schema_version')
            else:
                cases['schema_version'] = version
            with self.subTest(version=version), self.assertRaises(EvaluationInputError):
                evaluate_suite(self.write('cases.json', json.dumps(cases)), EVIDENCE, BASELINE)

    def test_report_cannot_overwrite_input(self):
        original = BASELINE.read_text(encoding='utf-8')
        p = self.write('runs.json', original)
        self.assertEqual(self.cli(p, p), 1)
        self.assertEqual(p.read_text(encoding='utf-8'), original)

    def test_report_path_error_returns_one(self):
        self.assertEqual(self.cli(report=self.root), 1)

    def test_aggregate_cost_overflow_rejected(self):
        runs = json.loads(BASELINE.read_text(encoding='utf-8'))
        for run in runs['runs']:
            run['cost_usd'] = 1e308
        with self.assertRaises(EvaluationInputError):
            evaluate_suite(CASES, EVIDENCE, self.write('runs.json', json.dumps(runs)))

    def test_oversized_integer_telemetry_returns_one(self):
        for field in ('latency_ms', 'cost_usd'):
            with self.subTest(field=field):
                runs = json.loads(BASELINE.read_text(encoding='utf-8'))
                runs['runs'][0][field] = 10 ** 400
                self.assertEqual(self.cli(self.write('runs.json', json.dumps(runs))), 1)

    def test_oversized_integer_contract_rejected(self):
        for field in ('max_latency_ms', 'max_cost_usd'):
            with self.subTest(field=field):
                cases = json.loads(CASES.read_text(encoding='utf-8'))
                cases['cases'][0][field] = 10 ** 400
                with self.assertRaises(EvaluationInputError):
                    evaluate_suite(self.write('cases.json', json.dumps(cases)), EVIDENCE, BASELINE)

    def test_cli_baseline_report(self):
        report = self.root / 'baseline.json'
        self.assertEqual(self.cli(report=report), 0)
        self.assertTrue(json.loads(report.read_text(encoding='utf-8'))['suite_passed'])

    def test_cli_regression_report(self):
        report = self.root / 'regression.json'
        self.assertEqual(self.cli(REGRESSION, report), 2)
        self.assertFalse(json.loads(report.read_text(encoding='utf-8'))['suite_passed'])

    def test_unexpected_run_rejected(self):
        runs = json.loads(BASELINE.read_text(encoding='utf-8'))
        runs['runs'][0]['case_id'] = 'unknown-case'
        self.assertEqual(self.cli(self.write('runs.json', json.dumps(runs))), 1)


if __name__ == '__main__':
    unittest.main()
