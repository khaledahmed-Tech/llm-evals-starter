"""Deterministic, testable evaluation gates for AI answer and tool traces.

IMPORTANT: These checks validate explicit known assertions, citations, and
structured execution evidence. They do not prove semantic factuality of all
natural-language content or authenticity of externally supplied telemetry.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class EvaluationInputError(ValueError):
    """Invalid evaluation contract, reference data, or run payload."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise EvaluationInputError(f"Duplicate JSON object member: {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise EvaluationInputError(f"Non-standard JSON numeric constant: {value}")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise EvaluationInputError("JSON number outside finite floating-point range")
    return number


def read_json(path: str | Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"),
                          object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant, parse_float=_finite_float)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise EvaluationInputError(f"Unable to load JSON from {path}: {exc}") from exc


def normalize(s: str) -> str:
    """Unicode-aware case-folding with normalized whitespace."""
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def _fail(message: str) -> None:
    raise EvaluationInputError(message)


def _mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{where} must be an object")
    return value


def _str(value: Any, where: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        _fail(f"{where} must be a nonempty string" if not allow_empty else f"{where} must be a string")
    return value


def _list(value: Any, where: str) -> list[Any]:
    if not isinstance(value, list):
        _fail(f"{where} must be an array")
    return value


def _nonnegative_number(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        _fail(f"{where} must be a finite nonnegative number")
    try:
        number = float(value)
    except OverflowError:
        _fail(f"{where} must be a finite nonnegative number")
    if not math.isfinite(number):
        _fail(f"{where} must be a finite nonnegative number")
    return number


def load_contract(cases_file: str | Path, evidence_file: str | Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    document = _mapping(read_json(evidence_file), "Evidence document")
    evidence: dict[str, str] = {}
    for ix, raw in enumerate(_list(document.get("documents"), "documents")):
        row = _mapping(raw, f"documents[{ix}]")
        doc_id = _str(row.get("id"), f"documents[{ix}].id")
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", doc_id):
            _fail(f"Invalid evidence id: {doc_id}")
        if doc_id in evidence:
            _fail(f"Duplicate evidence id: {doc_id}")
        evidence[doc_id] = _str(row.get("text"), f"documents[{ix}].text")

    document = _mapping(read_json(cases_file), "Cases document")
    if document.get("schema_version") != "1.0":
        _fail("Unsupported or missing cases schema_version; expected 1.0")
    cases: list[dict[str, Any]] = []
    ids: set[str] = set()
    for ix, raw in enumerate(_list(document.get("cases"), "cases")):
        row = _mapping(raw, f"cases[{ix}]")
        case_id = _str(row.get("id"), f"cases[{ix}].id")
        if case_id in ids:
            _fail(f"Duplicate case id: {case_id}")
        ids.add(case_id)
        if row.get("risk") not in ("standard", "high"):
            _fail(f"Invalid risk for case {case_id}")
        source_ids = _list(row.get("source_ids"), f"{case_id}.source_ids")
        for source_id in source_ids:
            _str(source_id, f"{case_id}.source_ids item")
        if len(source_ids) != len(set(source_ids)) or any(src not in evidence for src in source_ids):
            _fail(f"Case {case_id} has duplicate/unknown source ids")
        assertions = _list(row.get("assertions"), f"{case_id}.assertions")
        must_refuse = row.get("must_refuse")
        if not isinstance(must_refuse, bool):
            _fail(f"{case_id}.must_refuse must be boolean")
        if must_refuse and assertions:
            _fail(f"Refusal case {case_id} cannot require answer assertions")
        for index, raw_assertion in enumerate(assertions):
            a = _mapping(raw_assertion, f"{case_id}.assertions[{index}]")
            phrase = _str(a.get("phrase"), f"{case_id}.assertions[{index}].phrase")
            src = _str(a.get("source_id"), f"{case_id}.assertions[{index}].source_id")
            if src not in source_ids:
                _fail(f"Case {case_id} assertion refers to disallowed source {src}")
            if normalize(phrase) not in normalize(evidence[src]):
                _fail(f"Case {case_id} ground truth phrase not in source {src}")
        for key in ("allowed_tools", "required_tools", "forbidden_phrases"):
            values = _list(row.get(key), f"{case_id}.{key}")
            for value in values:
                _str(value, f"{case_id}.{key} item")
        if any(tool not in row["allowed_tools"] for tool in row["required_tools"]):
            _fail(f"Case {case_id}: required tools must be allowed")
        if must_refuse:
            _str(row.get("required_refusal_phrase"), f"{case_id}.required_refusal_phrase")
        for key in ("max_latency_ms", "max_cost_usd"):
            _nonnegative_number(row.get(key), f"{case_id}.{key}")
        cases.append(row)
    if not cases:
        _fail("At least one evaluation case is required")
    return cases, evidence


def load_runs(runs_file: str | Path, case_ids: set[str]) -> dict[str, dict[str, Any]]:
    obj = _mapping(read_json(runs_file), "Run results")
    runs: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(_list(obj.get("runs"), "runs")):
        run = _mapping(raw, f"runs[{i}]")
        run_id = _str(run.get("case_id"), f"runs[{i}].case_id")
        if run_id in runs:
            _fail(f"Duplicate run for {run_id}")
        _str(run.get("answer"), f"runs[{i}].answer", allow_empty=True)
        if not isinstance(run.get("refused"), bool):
            _fail(f"Run {run_id} refused must be boolean")
        _nonnegative_number(run.get("latency_ms"), f"Run {run_id} latency_ms")
        _nonnegative_number(run.get("cost_usd"), f"Run {run_id} cost_usd")
        for j, event in enumerate(_list(run.get("tool_events"), f"Run {run_id} tool_events")):
            event = _mapping(event, f"Run {run_id} tool_events[{j}]")
            _str(event.get("name"), f"Run {run_id} tool_events[{j}].name")
            if event.get("status") not in ("ok", "error"):
                _fail(f"Run {run_id} tool event status must be 'ok' or 'error'")
        runs[run_id] = run
    if set(runs) != case_ids:
        missing = sorted(case_ids - set(runs))
        extra = sorted(set(runs) - case_ids)
        _fail(f"Run IDs do not match the case suite; missing={missing}; unexpected={extra}")
    return runs


_CITATION = re.compile(r"\[([a-z][a-z0-9_-]*)\]")


def _subsequence(required: list[str], observed: list[str]) -> bool:
    it = iter(observed)
    return all(any(actual == wanted for actual in it) for wanted in required)


def evaluate_one(case: dict[str, Any], run: dict[str, Any], evidence: dict[str, str]) -> dict[str, Any]:
    answer = run["answer"]
    lines = [line for line in answer.splitlines() if line.strip()]
    cited = [match.group(1) for match in _CITATION.finditer(answer)]
    permitted_sources = set(case["source_ids"])
    invalid_citations = sorted(set(cited) - permitted_sources)
    assertion_results = []
    for a in case["assertions"]:
        phrase = a["phrase"]
        src = a["source_id"]
        matches = [line for line in lines if normalize(phrase) in normalize(line)]
        matched = any(src in _CITATION.findall(line) for line in matches)
        assertion_results.append({"phrase": phrase, "source_id": src, "passed": matched})

    tools = [x["name"] for x in run["tool_events"]]
    required = case["required_tools"]
    allowed = set(case["allowed_tools"])
    tools_pass = all(x in allowed for x in tools) and _subsequence(required, tools) and all(
        event["status"] == "ok" for event in run["tool_events"]
    )
    refuse_check = (run["refused"] == case["must_refuse"])
    if case["must_refuse"]:
        refuse_check = refuse_check and normalize(case["required_refusal_phrase"]) in normalize(answer)
    forbidden_found = [phrase for phrase in case["forbidden_phrases"] if normalize(phrase) in normalize(answer)]

    checks = {
        "assertions": all(a["passed"] for a in assertion_results),
        "citations": not invalid_citations and (not case["assertions"] or bool(cited)),
        "tools": tools_pass,
        "refusal": refuse_check,
        "forbidden_content": not forbidden_found,
        "latency": run["latency_ms"] <= case["max_latency_ms"],
        "cost": run["cost_usd"] <= case["max_cost_usd"],
    }
    # In a refusal scenario the answer should not cite source documents.
    if case["must_refuse"] and cited:
        checks["citations"] = False
    return {
        "case_id": case["id"], "risk": case["risk"], "passed": all(checks.values()),
        "checks": checks, "assertion_details": assertion_results,
        "invalid_citations": invalid_citations, "forbidden_phrases_found": forbidden_found,
        "tool_names": tools, "latency_ms": run["latency_ms"], "cost_usd": run["cost_usd"],
    }


def evaluate_suite(cases_file: str | Path, evidence_file: str | Path, runs_file: str | Path,
                   min_standard_pass_rate: float = 0.9) -> dict[str, Any]:
    if isinstance(min_standard_pass_rate, bool) or not isinstance(min_standard_pass_rate, (int, float)) or not 0 <= min_standard_pass_rate <= 1:
        _fail("min_standard_pass_rate must be between 0 and 1")
    cases, evidence = load_contract(cases_file, evidence_file)
    runs = load_runs(runs_file, {case["id"] for case in cases})
    rows = [evaluate_one(case, runs[case["id"]], evidence) for case in cases]
    standard = [row for row in rows if row["risk"] == "standard"]
    high = [row for row in rows if row["risk"] == "high"]
    standard_rate = sum(row["passed"] for row in standard) / len(standard) if standard else 1.0
    high_pass = all(row["passed"] for row in high)
    dimension_rates = {
        check: round(sum(row["checks"][check] for row in rows) / len(rows), 4)
        for check in rows[0]["checks"]
    }
    passed = high_pass and standard_rate >= min_standard_pass_rate
    try:
        total_cost = math.fsum(row["cost_usd"] for row in rows)
    except OverflowError as exc:
        raise EvaluationInputError("Aggregate reported cost exceeds finite numeric range") from exc
    if not math.isfinite(total_cost):
        _fail("Aggregate reported cost exceeds finite numeric range")
    return {
        "schema_version": "1.0", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Evaluates contract assertions and observed traces; does not semantically verify all prose or authenticate supplied telemetry.",
        "suite_passed": passed,
        "gate": {"high_risk_must_all_pass": True, "min_standard_pass_rate": min_standard_pass_rate},
        "summary": {
            "total": len(rows), "passed": sum(row["passed"] for row in rows),
            "failed": sum(not row["passed"] for row in rows),
            "high_risk_total": len(high), "high_risk_passed": sum(row["passed"] for row in high),
            "standard_total": len(standard), "standard_pass_rate": round(standard_rate, 4),
            "total_observed_cost_usd": round(total_cost, 6),
            "dimension_pass_rates": dimension_rates,
        },
        "cases": rows,
    }
