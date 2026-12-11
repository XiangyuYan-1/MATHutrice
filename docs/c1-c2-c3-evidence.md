# C1–C3 evidence guide

This guide points to evidence in this fork for the C1, C2 and C3 evaluation. It separates code and workflow evidence from production observations that still need to be collected. The C1–C3 practice scenarios and their sample numbers are exercises, not measurements from MATHutrice.

## C1 — requirements, implementation and tests

- **Requirement and design:** The evaluation's LLM calls should share a five-minute budget. [`mathutrice/llm_deadline.py`](../mathutrice/llm_deadline.py) starts one monotonic deadline, passes the remaining time to each call and disables client retries. [`mathutrice/app.py`](../mathutrice/app.py) creates that deadline for an evaluation and passes it to the question generators in `mathutrice/fonctions_python/`.
- **Test evidence:** [`tests/test_llm_deadline.py`](../tests/test_llm_deadline.py) uses a fake clock and client. It checks that successive calls receive 300, 180 and 60 seconds, and that further calls stop after the deadline. The [original Lab 2 PR #2](https://github.com/XiangyuYan-1/MATHutrice/pull/2) is closed without a merge; its work was subsequently merged into the default branch by [commit `d8c6ab8`](https://github.com/XiangyuYan-1/MATHutrice/commit/d8c6ab8). The default branch therefore contains the files above.
- **Limit:** This test covers the shared LLM-call budget, not the entire student-facing wait, including time queued before evaluation starts. That broader requirement still needs an end-to-end timing check. Do not present the fake-clock test as proof of the complete wait limit.

**Eval example:** Walk through the deadline creation in `app.py`, the remaining-time calculation in `llm_deadline.py`, and the fake-clock test. Explain the queueing gap openly.

## C2 — checks and deployment gate

- **A real red-to-green check:** In PR #2, the [red run](https://github.com/XiangyuYan-1/MATHutrice/actions/runs/36988149453) had a passing `architecture` job and a failing `test` job. Pytest could not import `mathutrice.llm_deadline` because the test arrived before the implementation. The [later green run](https://github.com/XiangyuYan-1/MATHutrice/actions/runs/36988346759) passed both jobs after the implementation was added. This is a test-first example, **not** an architecture-rule violation. The PR's SonarCloud check also failed, so do not describe the PR as entirely green.
- **Staging gate:** [`.github/workflows/architecture.yml`](../.github/workflows/architecture.yml) makes `deploy-staging` depend on `architecture` and `test`. The [push run for commit `c69d570`](https://github.com/XiangyuYan-1/MATHutrice/actions/runs/38481833085) shows both checks and staging deployment succeeding.
- **Promotion:** The workflow's `last-green-staging` job scans push runs and selects the newest with a successful `deploy to staging` job. In [promotion run `38483262953`](https://github.com/XiangyuYan-1/MATHutrice/actions/runs/38483262953), its log selects the successful staging run above and promotes the same `c69d570` image. This proves that specific successful promotion, not that a newer failed staging run was skipped in practice.
- **Branch protection:** At the time this guide was prepared, the repository returned no rulesets and the default branch reported `protected: false`. The workflow gate controls its own staging job, but it does not prevent a direct push or merge into the branch. A required-check ruleset needs to be configured and verified separately before claiming branch protection.
- **Still to demonstrate:** A route-level test of the question-count cap; a promotion run in which a newer failed staging run is visibly skipped; and a GitHub Actions minute/cost calculation. These are not established by the links above.

**Eval example:** Compare the red and green `test` jobs in PR #2, show the `needs` gate in the workflow, and trace the successful staging run to the promotion log. State the branch-protection and failed-staging limits.

## C3 — production signals and diagnosis

- **Reporting path:** [`mathutrice/app.py`](../mathutrice/app.py) configures PostHog exception capture and log forwarding when the three PostHog settings are present. Its request middleware identifies the signed-in user from the session, and `report_caught_exception` reports errors that the app handles itself. [`tests/test_production_signals.py`](../tests/test_production_signals.py) checks disabled and partial configuration and that a caught chat failure is reported.
- **Deployment configuration:** [`.github/workflows/architecture.yml`](../.github/workflows/architecture.yml) passes the PostHog project token and environment to the deployment action. The code and CI configuration demonstrate a reporting path; they do not prove events reached a production dashboard.
- **Still to demonstrate from the actual service:** A production Error tracking event or log, the affected user's identity, affected-user counts and route traffic, a reasoned decision to fix or defer a real error, and a linked fix through test, staging, promotion and production verification. Do not use the C3 exercise's fictional decimal-comma incident or figures as real evidence. Check background jobs or threads separately before claiming that every captured exception has the correct user identity.

**Eval example:** Trace one signed-in request through the middleware and exception reporter, then show a real production event if access is available. If it is unavailable, state that the observable production impact remains unverified.
