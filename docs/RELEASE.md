# JME v0.2 release candidate — independent competition engineering

The frozen v0.1 source and evidence are retained as historical baseline. New code is additive; the public development suite is v0.2, and the wire contract remains 0.1.0. Weights remain 40% perception, 25% fusion efficiency, 20% audio-policy correctness and 15% edge efficiency. No new scoring weight or real-world safety threshold is introduced. The v0.2 suite randomizes balanced labels and case IDs, independently samples link/visibility/alert flags, adds future/conflict cases, and uses conservative DUCK when no usable evidence is available. This is a proposed public suite revision for team review, not a secret holdout. All seeds and truth in public artifacts are intentionally public.

## Run
```sh
python -m unittest discover -s tests -v
python -m swarmbench.release --out dist
python -m swarmbench.edge dist/example_request.json
```
Open the generated dist/index.html offline. Release output includes all case rows, reproducibility checks, exact test log, manifest and SHA-256 list. No paid resources, real device commands, network or chain submission. Do not run while driving or operating a robot/UAV.

## Admission
- Simulation gate: all tests, eligible trusted policies, complete rows, repeated deterministic P/F/A and zero-reward handling. Wall time and Python traced memory are host-dependent and not hardware-certified.
- Pinea/embedded: mock adapter only. Requires actual board, supported model/runtime, offline network check and bench evidence.
- Swarm transport: simulated peer payload only. Needs radio, clock/frame and authorized controlled-site tests.
- Open miner admission: BLOCKED. No arbitrary code execution; no secret holdout, resource-isolated sandbox or authenticated physical evidence.
- Chain: BLOCKED. Requires explicitly authorized Testnet, current SDK adapter, wallet custody and on-chain receipt; no mainnet registration or spending.
- Production/physical operation: NOT ADMITTED. Requires independent hardware, safety, security and domain-specific review. A higher benchmark score is not a deployment approval.

## Parallel workstreams
Lee — dev/architecture: own interface, score contract, release gate and business proposal.
Mouchili — dev/swarmbench: own scenario replay, domain baselines, validator, withheld-test design (never commit private seeds/labels in a public repo).
Jiajia Chen — dev/pinea-edge: own authorized Pinea sensor adapter and state-to-audio software; use mock boundary until real evidence exists.
Yanru — dev/embedded-demo: own bench wiring, offline demo, recording and pitch deck.
Changes to shared interface or score require joint review and explicit version bump. Build/test evidence must match the reviewed commit. Each workstream opens a PR; merge only after required CI and review. No proprietary project dependencies or unrelated source material.
