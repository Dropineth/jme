# Mouchili contribution: reviewed integration candidate

**Scope:** independent JME competition repository; no private external project or proprietary protocol. Preserve the main v0.1/v0.2/v0.3 history. The complete original contribution is stored in contrib/mouchili_v02; its two original SHA-256 manifests are verified without modifying files. Original result JSON is losslessly stored as gzip. Do not replace historical scores with new scores.

## Review

Mouchili materially improves the benchmark: four-agent heterogeneous teams, three paired loss conditions, relative frame conversion and uncertainty, separate public/private aggregate reports, strict schema and POSIX reference-process limits. Reported overall public scores: .59026 / .65940 / .67028. Private aggregate: .58421 / .73129 / .75665. Public 50% loss and private tunnel subgroup underperform basic fusion. The private run has not been independently reproduced.

P0 blocking flaw: original truth is determined by case-index parity, and the index is exposed in input IDs; a private seed alone cannot prevent this leakage. Original isolation is trusted-reference only, not an external miner sandbox. Original request roster is not bound to incoming source/frame and source==origin is not identity proof. The original 250ms worker startup test timed out in the integrator's Python 3.13 environment; historical files remain unmodified. An explicit 2s approved-worker launch envelope is separate from the unchanged 25ms per-case inference budget. No physical hardware/real radio evidence is present.

## Versioned remediation

Root swarmbench/mouchili_integration.py is a **0.2.1 integration candidate**, not the original benchmark. Independently shuffle balanced labels per domain, complement the symmetric synthetic observation probabilities when labels differ, make all identifiers opaque and shuffle evaluation order. Keep paired loss cases and weights 40/25/20/15. Corrected public replays use the same four metric families and stricter roster/frame input gate; no usable observation plus no local visibility yields explicit unknown/DUCK, native alert MUTE. This is a new evaluation profile; do not claim its scores are directly comparable to the original or that opaque IDs alone prove anti-gaming. New private evaluation is NOT RUN. Physical and external miner gates remain blocked.

The v0.3 authenticated HOST LOOPBACK fixture bridge feeds normalized observations into the v0.2 request schema without repeating the coordinate transform. Only fixture context is used; delivered_at_ms is a fixture decision time, not real radio latency. Source registry is supplied by the trusted host. Raw external sensor ingestion, PKI, independent localization, real hardware/radio, full sandbox, live metagraph/netuid and commercial deployment remain out of scope for this candidate.

## Workstream handoff

- Lee: review and freeze contract version/weights, approve candidate profile, independently review anti-gaming and external sandbox before any chain submission. Never use historical leaked benchmark for actual rewards.
- Mouchili: review the label permutation and opaque IDs, verify paired loss tests, improve public 50% loss and tunnel robustness without tuning on historical private scores. Freeze code and run a fresh validator-only high-entropy private holdout out-of-band; publish aggregate evidence with commit/digests only.
- Jiajia: use the structured v0.2 request and synthetic adapter step() output as the Pinea integration boundary. Real camera/IMU observations and source registry require actual device evidence; weather/movement/music composition are application context, not benchmark ground truth. Local audio generation remains a separate module. Preserve native alert priority.
- Yanru: show the actual historical metrics and their negative subgroups, clearly label the public replay and private contributor aggregate. For new demo use the exact CI artifact and bridge decisions, never illustrative results as measurements. Integrate Pinea output, visuals and audio only when actual bench evidence exists.

## Run

From repository root: python -m unittest discover -s tests -v
Then: python -m swarmbench.mouchili_integration --out dist-mouchili
Verify: cd dist-mouchili && sha256sum -c SHA256SUMS

Original snapshot tests: cd contrib/mouchili_v02 && python -m unittest discover -s tests -v
The 0.2.1 release verifies the complete original manifests, deterministic original public P/F/A and case rows, corrected public splits, actual host loopback transport-to-adapter cases, approved worker parity and output digests. E is runtime specific. Do not expose private seed or row-level private data in GitHub or CI. No automatic merge, no paid deployment, no chain transaction or physical actuation.
