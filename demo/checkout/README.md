# Checkout incident · one cent too little

The service receives four 99-cent units. Applying the 15% promotion to each item first gives 60 cents off. Applying it once to the 396-cent cart gives 59 cents off. The API should return 337 cents due. A second case checks half-up rounding on a ten-cent cart.

The original modules remain intentionally faulty. This is an independent Docker replay fixture, separate from the dashboard samples. From the prepared project root in PowerShell run

~~~powershell
$env:RUN_DOCKER='1'
python -m pytest tests/e2e/test_checkout.py -v
~~~

The test runs the original baseline, checks a specific failing assertion, applies the reviewed one-line change in memory and verifies both regression cases, the existing test, Ruff and Bandit. No model access is needed to replay. The reviewed test was formatted and extended with the boundary case from the second session.

## Codex CLI 0.177.3 · isolated read-only sessions

- [Diagnosis](../../docs/evidence/checkout/diagnosis.json) used medium effort to trace the FastAPI and Pydantic input through pricing into Decimal rounding and generate a regression.
- [Independent review](../../docs/evidence/checkout/review.json) used low effort for a narrow arithmetic check and minimal change. It received the same original modules without the first response.

Each JSON contains the complete synthetic prompt, answer, requested model, effort, UTC time, elapsed seconds and reported usage. An initial gpt-5.4 selection was rejected by the account. The successful calls selected gpt-6.3-astra from the CLI model list. Neither invocation ran code or wrote files. The requested effort is distinct from the reported reasoning token count.
