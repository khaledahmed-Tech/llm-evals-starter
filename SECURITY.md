# Security and intended use

This is an offline reference evaluator for structured AI traces, not an application runtime or security enforcement layer. It does not execute tools, call models, verify real-world claims, or authenticate telemetry. Keep evaluation contracts and risk labels under trusted change control and obtain traces from a trusted executor for real integrations.

Use bounded, locally controlled JSON inputs and a dedicated output directory. Do not submit secrets, personal information or proprietary traces to public issues or sample files. The included adversarial fixture is synthetic test data, not an instruction to execute.

There is no hosted service or guaranteed security support commitment. To report a vulnerability privately, use the repository’s [Security advisories page](https://github.com/khaledahmed-Tech/llm-evals-starter/security/advisories) and select **Report a vulnerability**. Do not post sensitive vulnerability details publicly. Include a minimal synthetic reproduction; do not include credentials or proprietary data.
