# Architecture and operating model

The API validates a Pydantic envelope, redacts known secrets and hashes normalized fields. A unique fingerprint and separate delivery receipts deduplicate submissions. Job state and timeline live in one versioned incident row. Optimistic locking prevents concurrent claims from both committing. The worker polls once per second and extends its lease at transitions. A stale lease routes to human review on restart. Cancellation fences subsequent database commits. Already running commands can run to their timeout.

The state machine in app/orchestration/state_machine.py validates edges. Elapsed seconds measure wall time since the preceding transition, including queue or human delay. Individual provider and runner timings measure calls. The repair loop reuses an immutable failing test and original snapshot. Candidate verification failures feed the next attempt. Invalid inputs, policy breaches, infrastructure errors and reproduction failures stop early. Manual retry retains prior evidence. Review decisions are explicit. A failed publication requires manual reconciliation.

Success rate counts verified candidates divided by verified plus terminal failed repairs. A verified candidate remains verified if declined. Average completion includes reviewer wait and dry runs. Neither metric measures production uptime.

The service targets small local workloads. Metrics currently scan records. Restrict access to the database and plan retention before scaling. Readiness checks database access only. Check worker logs and Docker separately. HTTP responses include X-Request-ID. Agent logs use the incident ID to correlate work across processes.
