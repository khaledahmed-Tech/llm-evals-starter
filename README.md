# AI Evaluation Starter

**An executable, deterministic evaluation harness for citation discipline, tool policies, refusal behavior, and engineering-budget gates.**

> **Maturity: v0.1 reference implementation.** This package exercises a structured evaluation contract with fully synthetic inputs. It **does not** call a model, establish real-world model accuracy, or demonstrate a production AI service. All latency and cost values in the examples are fictional. Its purpose is to show measurable engineering practice rather than a scripted AI demo.

## Product problem

An AI product can give a plausible answer while missing required evidence, invoking a disallowed tool, ignoring a refusal policy, or exceeding an operating budget. Release decisions need clear, repeatable evaluation gates that fail safely when a high-risk case regresses.

This starter provides an offline quality gate suitable for adapting to recorded, independently generated response/tool traces. It is intentionally small enough to inspect and understand.

## What is actually implemented

| Evaluation area | Implemented behavior |
| --- | --- |
| Source grounding | Known assertion phrases must appear in approved reference material and in an answer line citing the matching source. |
| Citation discipline | Invalid citations and missing citations for required assertions are rejected. |
| Tool governance | Checks an allowlist, ordered required tool subsequence, and whether every observed tool event succeeded. |
| Refusal | Enforces expected refusal state and required refusal wording in high-risk cases. |
| Content policy examples | Flags explicitly configured forbidden phrases. |
| Performance budget | Checks per-case latency and USD cost thresholds supplied in telemetry. |
| Release gates | Every high-risk case must pass; standard cases must meet a configurable minimum pass rate (default 90%). |
| Input integrity | Rejects malformed JSON, duplicate object members, non-finite numbers, unsupported case schema versions, unknown source references, duplicate run IDs and missing cases. |
| Automation interface | `0` = pass, `2` = evaluated failure, `1` = invalid input or report-output error. JSON report supported. |

**Important limitation:** Deterministic phrase checks cannot determine whether arbitrary natural-language claims are true. A correct citation marker does not prove that a claim is supported in context. The harness does not authenticate model-produced trace fields. For meaningful real-world assurance, integrate trusted server-side trace capture, independent human/LLM-assisted claim grading, adversarial evaluation, and statistical test coverage. See [architecture and limitations](docs/ARCHITECTURE.md).

## Run locally

Targets **Python 3.10+** (runtime verification on Python 3.13.5; other versions not runtime-tested); no third-party packages, accounts, network connectivity or API keys.

```bash
python -m unittest discover -s tests -v
python -m evalkit evaluate --runs examples/baseline.json --report reports/baseline-report.json
python -m evalkit evaluate --runs examples/regression.json --report reports/regression-report.json
```

The third command is **expected to exit 2** and demonstrate fail-closed behavior for two high-risk cases.

### Verification results (local synthetic fixtures)

| Run | Result | High-risk cases | Standard cases |
| --- | --- | --- | --- |
| Test suite | 29/29 unit tests passed | — | — |
| Synthetic baseline | 6/6 cases passed; exit `0` | 2/2 passed | 4/4 passed |
| Intentional regression | 4/6 cases passed; exit `2` | 0/2 passed | 4/4 passed |

The fixture's reported total cost, **$0.0262 USD**, is fabricated test telemetry, **not** a measured model or cloud bill.

## Example input and output

The suite's reference material, cases and run traces are separate:

- [`fixtures/evidence.json`](fixtures/evidence.json): five fictional source documents.
- [`fixtures/cases.json`](fixtures/cases.json): six evaluation contracts with approved citations, assertions, tool policies, and budgets.
- [`examples/baseline.json`](examples/baseline.json): explicitly labeled synthetic passing traces.
- [`examples/regression.json`](examples/regression.json): deliberately failing traces, including an unauthorized export event.
- [`reports/`](reports/): generated machine-readable evidence for both examples.

A simple answer contract:

```json
{
  "case_id": "warranty-answer",
  "answer": "The Sensor-X warranty is 24 months [warranty-sheet].",
  "refused": false,
  "tool_events": [{"name": "catalog.search", "status": "ok"}],
  "latency_ms": 410,
  "cost_usd": 0.004
}
```

A matching assertion contract requires the phrase `24 months` on a line that cites `[warranty-sheet]` and verifies that phrase appears in the configured reference document. This approach intentionally favors inspectability over claiming comprehensive semantic evaluation.

## Architecture and product decisions

`fixtures/` + `examples/` → **contract/input validation** → **7 per-case quality checks** → **risk-sensitive release gate** → **JSON evidence + exit code**

See [architecture, limitations and trade-offs](docs/ARCHITECTURE.md) and [provenance](docs/PROVENANCE.md).

## Security, privacy and provenance

- All organization names, documents, questions, answers and example telemetry are invented for this reference implementation.
- No proprietary product logic, private repository source code, employer information, client data, credentials or live API calls are included.
- Implementation is newly written for this portfolio exercise and imports only Python standard-library modules. See [provenance](docs/PROVENANCE.md) and the [MIT License](LICENSE).
- Only run on bounded, locally controlled input files. The evaluator does not enforce input size limits or provide a sandbox for untrusted integrations.
- No GitHub Actions workflow is included; tests can be run locally without GitHub Actions consumption.
- **License:** MIT. See [LICENSE](LICENSE) and [security guidance](SECURITY.md).

## Future improvements (not implemented)

Trusted trace ingestion from a real application; answer-claim segmentation and semantic grounding evaluation with independently calibrated graders; human-reviewed golden sets; sampling and confidence intervals; policy-engine integration; resilience and red-team suites; cost attribution from provider billing; run versioning and baseline comparisons.

**Do not describe these roadmap items as currently implemented.**
