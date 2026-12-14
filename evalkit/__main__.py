"""CLI: python -m evalkit evaluate --cases ... --evidence ... --runs ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import EvaluationInputError, evaluate_suite


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline AI answer/trace evaluation gates")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("evaluate", help="Evaluate a complete set of structured run traces")
    run.add_argument("--cases", default="fixtures/cases.json")
    run.add_argument("--evidence", default="fixtures/evidence.json")
    run.add_argument("--runs", required=True)
    run.add_argument("--report", help="Write a machine-readable JSON report to this path")
    run.add_argument("--min-standard-pass-rate", type=float, default=0.9)
    args = parser.parse_args(argv)
    try:
        report = evaluate_suite(args.cases, args.evidence, args.runs, args.min_standard_pass_rate)
    except EvaluationInputError as exc:
        print(f"Input validation error: {exc}", file=sys.stderr)
        return 1
    if args.report:
        try:
            out = Path(args.report)
            for source in map(Path, (args.cases, args.evidence, args.runs)):
                if out.resolve() == source.resolve() or (out.exists() and out.samefile(source)):
                    raise EvaluationInputError("Report path must not overwrite an input file")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Report output error: {exc}", file=sys.stderr)
            return 1
    print(f"{'PASS' if report['suite_passed'] else 'FAIL'}: "
          f"{report['summary']['passed']}/{report['summary']['total']} cases; "
          f"high-risk {report['summary']['high_risk_passed']}/{report['summary']['high_risk_total']}; "
          f"standard pass {report['summary']['standard_pass_rate']:.0%}; "
          f"reported trace cost ${report['summary']['total_observed_cost_usd']:.4f}")
    for row in report["cases"]:
        if not row["passed"]:
            fails = ", ".join(k for k, v in row["checks"].items() if not v)
            print(f"  FAIL {row['case_id']}: {fails}")
    return 0 if report["suite_passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
