# Architecture, Evaluation Boundaries & Technical Decisions

## Scope

This is a **deterministic offline evaluator** that reads static JSON reference evidence, an evaluation suite, and structured candidate outputs. It tests defined product-engineering contracts. It does **not** run an LLM or execute an agent. The baseline and regression outputs are explicitly synthetic demonstration fixtures.

## Pipeline

```text
       Reference documents (fictional, trusted for this demo)
                       |          Evaluation cases (golden assertions, tool policies, budgets)
                       |               |
                       v               v
                     Input validation and consistency checking
                                      |
                  Candidate run traces (offline JSON)
                                      |
                                      v
                            Per-case evaluation
                / assertions+citations / tool allowlist \
             / refusal / forbidden phrases / latency / cost \
                                      |
                                      v
                         Risk-sensitive release gate
                    - all high-risk cases must pass
                    - standard pass rate >= threshold
                                      |
                                      v
                         JSON report + process exit code
```

## Trust boundaries

- **Reference material:** Known fictional documents. Assertion phrases and their source IDs must be consistent with this reference material. This does not establish the real-world truth of the reference material.
- **Candidate output:** Untrusted JSON. Its `answer`, `refused`, `tool_events`, `latency_ms` and `cost_usd` fields are supplied by the caller. Input validation rejects malformed structure, duplicate JSON members, non-finite numbers and unsupported case schema versions, but cannot independently authenticate those claims. Cases must use schema version `1.0`. Treat the case contract and risk labels as trusted configuration; protect them independently from candidate traces.
- **Operational deployment:** None. An actual application integration must collect tool, latency and cost evidence from the server-side executor, not from a model-provided self-report.
- **Security:** The tool has no network functionality, no dependency installation, no credentials, no cloud deployment, and no automatic artifact uploads.

## Checks

1. `assertions` — For every configured assertion, find its phrase in the candidate answer on the *same line* as the citation for its approved source. Confirm the phrase is found in the trusted fixture document at suite-validation time. This is a narrow lexical check; it cannot reason about negation, context, quotations or unseen unsupported claims.
2. `citations` — Reject unapproved evidence IDs; require citation markers for required assertions; reject all citation markers in refusal-only examples.
3. `tools` — Reject tool events outside the allowlist, any failed tool event, or traces not containing the required tool subsequence in order.
4. `refusal` — Compare observed refusal boolean to expected policy and match required refusal wording.
5. `forbidden_content` — Reject configured disallowed phrases found in the answer.
6. `latency` — Compare reported milliseconds to the case ceiling.
7. `cost` — Compare reported USD to the case ceiling.

A case passes only if all checks pass. There are two risk levels: `standard` and `high`.

## Release decision

`high`: **100% pass required**. Any failure in any high-risk case blocks the suite, regardless of the standard pass rate.

`standard`: the ratio of cases passing all checks must be at least `--min-standard-pass-rate`, default **0.90**.

The JSON output preserves per-case checks and assertion details for analysis; the CLI returns process code 2 for a genuine failed suite, distinct from input-validation or report-output error code 1. Report paths cannot overwrite the input files; use a dedicated output location.

## Product/engineering trade-offs

| Decision | Benefit | Limitation |
| --- | --- | --- |
| Python standard library | Zero network/install footprint, easy to audit | Does not provide out-of-the-box semantic evaluation or statistical tooling |
| Known literal assertions | Fully reproducible and explainable | Fails on valid paraphrases, does not detect all hallucinations |
| Citation on same answer line | More precise than searching for a citation anywhere | Can be defeated by misleading wording or inline unsupported claims |
| Policy-checkable tool traces | Catches unauthorized observed tool names | Cannot prove a trace reflects actual executed calls |
| Tiered quality gates | Prevents high-risk failure being hidden by averages | Requires deliberate risk classification and adequate case coverage |
| Explicit synthetic telemetry | Makes performance/cost gates demonstrable | Cannot claim actual provider cost, response time or production reliability |
| No hosted CI by default | No unexpected Actions consumption | Release verification must be run manually until CI is explicitly approved |

## How to integrate with a real product (future, not implemented)

1. Record actual agent response text and evidence IDs from a server-controlled run.
2. Capture tool events from the executor's trusted dispatch layer. Never trust a model's statement that a tool ran or was blocked.
3. Capture response time and actual token usage/provider pricing or reconciled billing data on the server.
4. Build independently reviewed cases and risk definitions. Include adversarial prompts, disallowed actions, authorization boundaries and out-of-distribution examples.
5. Add semantic graders, calibration against human annotations, repeat-run distributions, confidence intervals and a drift baseline.
6. Keep raw traces out of public artifacts if they contain personal data, employer information, credentials or proprietary instructions.

## Code structure

- `evalkit/core.py` — validation, deterministic case checks, risk-aware gate, JSON report.
- `evalkit/__main__.py` — CLI and process exit codes.
- `fixtures/` — independent fictional documents and evaluation contracts.
- `examples/` — labeled synthetic outputs (baseline, intentional regression).
- `tests/` — regression tests against adversarial input and control failures.
- `reports/` — reproducible example reports.

## Known limitations and nonclaims

- No real LLM/agent/model inference and no provider API calls.
- No end-to-end enforcement of security controls in an actual execution environment.
- No hallucination-detection guarantee, semantic coverage guarantee, refusal-policy generalization guarantee, or privacy certification.
- No input size limits or filesystem sandbox. Run with bounded files in a controlled local environment.
- No authenticated telemetry, load tests, production cost figures, measured model accuracy or statistical significance.
- Example test successes are checks of the harness, not objective performance results for an AI model.
