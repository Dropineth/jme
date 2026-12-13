# Mouchili execution prompt — SwarmBench v0.2

Work only in this independent repository. Read `AGENTS.md`, `docs/INTERFACE.md`, `CODEX_TASK.md`, `docs/MOUCHILI_V0.2.md`, `docs/ISOLATION_V0.2.md` and `docs/PRIVATE_EVALUATION_V0.2.md` first.

Goal: preserve v0.1 and the 0.40/0.25/0.20/0.15 weights while maintaining Mouchili’s versioned heterogeneous ground/air benchmark. Keep strict schemas, public/private evaluation hygiene, local frames and uncertainty, constrained/intermittent communication, stale-data rejection, per-domain evidence, reference isolation and honest limitations.

Do not modify Pinea/audio-engine work, pitch design, physical control, deployment or token operations. Do not claim real-world performance from synthetic results. Do not tune on private results. Any interface change requires a new candidate version and Lee’s review; any policy change requires public-only diagnostics, frozen tests and a fresh private seed.

Run the full tests and benchmark after changes. Record exact commands, counts, environment, failures and remaining work. Keep the original v0.1 evidence intact.
