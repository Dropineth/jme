# JME — Swarm Intelligence Subnet
**Proof of Intelligence AI Ideathon · Track 1: Build a Subnet · Shenzhen, 13 December 2026**

**One-line pitch:** Reward measurable improvements in collaborative physical intelligence; make that intelligence audible through Journey Music.

**Team:** Lee (architecture and mechanism), Mouchili (swarm intelligence and validator), Jiajia Chen / 陈佳佳 (edge AI and existing music engine), Yanru / 艳茹 (embedded integration and pitch).

## Release lock and evidence
- Official MVP: [release/ideathon-20261213](https://github.com/Dropineth/jme/tree/release/ideathon-20261213), exact source SHA [1215c44b5ea8dec04b68338c6370d2729e4fc65f](https://github.com/Dropineth/jme/tree/1215c44b5ea8dec04b68338c6370d2729e4fc65f). Use the immutable commit, not a moving branch head.
- [Frozen CI](https://github.com/Dropineth/jme/actions/runs/49076969663) and [source evidence archive](https://github.com/Dropineth/jme/actions/runs/49076969663/artifacts/16659848717), SHA-256: `737b3a7ebd375bed7c572c14bac1c9f6c1588f860775395ca3b3d85275d22032`. Four post-merge workflows passed. All internal archive digests checked; 216 public evaluation rows and positive candidate weights independently recomputed.
- Official judge rubric: outcome value 30%, incentive design 30%, architecture 20%, execution and demo 20%. The internal validator scoring contract is distinct and unchanged (P/F/A/E 40/25/20/15).
- Deterministic local JSON handoff is the primary demo. PR #8 (Mouchili's independent contribution/reviewed v0.2.1) and PR #9 (PCM evidence verification) are separately versioned candidates, not part of the frozen score. No private holdout scores, model weights, or proprietary assets are used as public competitive evidence.
- Track 1 proposal plus software MVP. Not an operating Bittensor subnet, independently validated real-world perception product, or certified physical safety system.

## 1. Introduction — measurable, scarce outcome (30%)
A moving vehicle, ground robot or UAV observes only part of the world; occlusion, unreliable connectivity, limited edge resources and absent global positioning can limit reliable local context. More raw messages do not necessarily improve a decision.

**Digital commodity:** a resource-bounded probability of obstruction in a specified local region and time, with uncertainty and a compatible application policy, using local and eligible peer observations. Ground truth is held by the evaluator. Scarcity is useful, timely information an isolated agent does not have, under a common resource constraint. It is not artificial token scarcity.

The first use case is an adaptive music SDK: motion, visual and environmental context influence the existing local Journey Music engine. It makes the result audible. The actual commodity is measurable context inference, not subjective music quality. Later markets may include embedded robot and UAV perception SDKs; customer demand and field efficacy remain hypotheses to validate.

## 2. Incentive and mechanism design (30%)
Freeze the task distribution, evaluator, limits, Basic Fusion baseline and evaluation window. Every assigned case counts. For binary ground truth y and prediction p:

- BS = mean((p-y)^2), P = 1-BS.
- F = clip((BS_local-BS)/max(BS_local, 1e-12), 0, 1) * (1-clip(mean input peer bytes / 8192, 0, 1)).
- A = fraction of oracle-matching NORMAL/DUCK/MUTE policies; native alert must have priority.
- E = 0.5*min(1, 1 ms / p95 latency) + 0.5*min(1, 65536 / peak traced bytes), denominators guarded.
- S = 0.40P + 0.25F + 0.20A + 0.15E.
- R_i = G_i * max(0, S_i-S_basic), provided the baseline is valid. G_i=1 only for an eligible complete evaluation. Normalize positive R values; if no positive improvement, issue no candidate weight intent.

**Actual frozen public replay, seed 42 (72 cases per policy, 216 evaluated rows):**

| Policy | Brier error | P | F | A | E | Score / 100 | Offline positive weight |
|---|---:|---:|---:|---:|---:|---:|---:|
| Local-only | 0.178461 | 0.821539 | 0 | 0.763889 | 1 | 63.14 | 0% |
| Basic Fusion | 0.121541 | 0.878459 | 0.287081 | 0.930556 | 1 | 75.93 | 0% |
| Uncertainty-aware | 0.083178 | 0.916822 | 0.480570 | 0.916667 | 1 | 82.02 | 100% |

The optimized reference reduces Brier error by 31.6% vs Basic Fusion, with score improvement 0.0609398. Its audio-policy match (91.7%) is below Basic Fusion (93.1%); not all metrics improve. Both fusion policies receive the same mean encoded peer bytes (818.49). F reflects improved inference per supplied input volume, not control over actual radio traffic. E is host-specific traced Python allocation and wall time, not physical edge benchmarking.

Only fixture UID 103 has positive improvement in this run. It receives 1.0 of the offline positive candidate weights, not 100% of actual network emissions. No live netuid, wallet, extrinsic or on-chain weight submission. Separate illustrative multi-miner example: eligible scores .82 and .79 over a .75 baseline yield .07/.04 improvements, hence 63.64%/36.36%. Invalid evaluations receive zero positive candidate weight.

**Three defense cases (actual fixture tests, then proposed network controls):**
1. Expired packet: 2 datagrams received, 1 eligible observation, 1 freshness rejection. No stale evidence enters the fused request.
2. Conflicting source: 3 datagrams, 1 eligible observation, 1 conflict rejection. Reject the implicated source rather than rewarding extra observations.
3. Memorization, copying or dishonest validator: proposed held-out challenges generated independently of visible identifiers, committed model versions, delayed labels, full-case accounting, independent replay/audit subsets and result-digest checks. The present public trusted runner cannot establish secret-holdout security, external-code isolation, Sybil resistance or independent validator consensus. Do not claim actual slashing. New independent holdout and sandbox must pass before open-miner admission.

## 3. Contributor design
Miner supplies a versioned fusion policy and answers a validator's bounded request. Current trusted references: local-only, basic fusion, uncertainty-aware fusion. The frozen application request schema is 0.1.0: scenario/agent identity, relative timestamp, target region and frame, local probability, visibility, peer availability, native alert, and peer event records with source/event, region/frame, observation/expiry times, position and uncertainty.

Output: scenario_id, p_blocked, uncertainty, audio_policy, outgoing_messages (empty for the current receive-only task). Uncertainty is a bounded heuristic, not a calibrated confidence interval. Limits: 8192 bytes encoded peer observations per case, 25 ms measured per-case runtime, 8 MiB traced allocation. No native actuator control or dependence on the chain for local application decisions.

The music engine consumes a separate `jme-music-command-0.1` envelope with fused probability, uncertainty, accepted peer count, cues, audio policy and expiry. The existing engine is reused, not retrained. Motion, weather and driver-state cues must retain provenance: water is a rain proxy; hand motion is not car speed; driver load is simulated or unknown. Command IDs bind payload content, not authenticated identity. The renderer must independently enforce local stop, expiry and native-alert priority.

## 4. Evaluator design
Use public seed-42 synthetic replay with 24 vehicle, 24 tunnel-robot and 24 UAV cases. Truth remains separate from policy inputs, though this public suite is not a secret holdout. Compare every case, recompute Brier, P/F/A/E and score, apply eligibility and fixed baseline. Public scenario identifiers are opaque; the reviewed Mouchili candidate addresses an independent historical leakage issue, but is not part of this frozen release.

Controlled host loopback produced six integration cases with 13/13 actual UDP datagrams received. **Fixed clear-region demonstration:** local p=0.50000000, uncertainty=1.00000000, DUCK; two valid synthetic peer observations (p=.08 and .12) yield fused p=0.02378646, uncertainty=.04757291, NORMAL. The expired/conflict cases each leave one usable peer; link-down leaves zero and DUCK; simulated native alert yields MUTE. These are controlled fixtures with synthetic truth and configured transforms, not road or RF measurements.

The locally available existing Journey Music reference engine was independently re-run using the same frozen CI commands and three labeled synthetic cue variations: 10/10 WAV captures verified, 40 seconds total, deterministic PCM replay, zero clipped samples; the simulated alert file contains zero nonzero samples. This confirms actual offline file rendering, not the final on-board model identity or live physical audio/mute. No model, proprietary audio asset, or private dataset is published with this proposal. The primary standalone offline stage page is a local team artifact, not proof of live hardware operation.

## 5. Business logic and market rationale
Open competition is attractive because different teams can optimize the same objective task and resource budget; a centralized model remains a valid comparator. Offer verified, versioned local SDKs to embedded and infotainment developers; test willingness to pay through a scoped integration pilot, then robotics/UAV collaboration SDKs and enterprise evaluation. Revenue hypothesis: license, integration, support and evaluation fees. Unit economics must use collected service revenue minus measured compute, validation, hardware, communications and support costs. Network emissions are not customer revenue. No signed customer or measured market adoption is asserted.

## 6. Architecture and workflow
```mermaid
flowchart LR
  A["Owner: fixed task and budget"] --> B["Validator: challenge"]
  B --> C["Miner: local plus eligible peers"]
  C --> D["Bounded context prediction"]
  D --> E["Validator: truth, score and eligibility"]
  E --> F["Positive improvement"]
  F --> G["Offline candidate weight intent"]
  D --> H["Existing local Journey Music engine"]
  G --> I["Reviewed model update"]
  I --> C
  J["Customer: SDK or service"] --> H
```
Realtime application execution is separate from asynchronous competition and model updates. No automatic deployment based on rank.

Reproduce from the exact official source:
```sh
git clone https://github.com/Dropineth/jme.git
cd jme
git checkout --detach 1215c44b5ea8dec04b68338c6370d2729e4fc65f
python -m unittest discover -s tests -v
python -m swarmbench.team_smoke --out dist-team
python -m swarmbench.release --out dist
(cd dist-team && sha256sum -c SHA256SUMS)
```
Use the original CI archive for the exact official measured leaderboard; a new run can vary in host timing and memory. Jiajia can use sample_music_command.json at the fixture's scenario clock (5000 ms), not pretend an old command is live. If live device integration is verified, generate fresh commands on its agreed clock. No production gate is relaxed.

## 3:30 pitch and 90-second demonstration
| Time | Section | Owner |
|---|---|---|
| 00:00–00:15 | Title and team | Lee |
| 00:15–00:40 | Pain, scarce digital commodity, buyer | Lee |
| 00:40–01:15 | Task, miner, validator, score and reward | Lee |
| 01:15–01:35 | Anti-gaming, implemented vs proposed | Lee/Mouchili |
| 01:35–03:05 | One continuous 90s demo | Yanru/Jiajia/Mouchili/Lee |
| 03:05–03:30 | Business and gated roadmap | Lee |

Relative demo timings: 0–25s motion/rain cue and existing-engine audio; 25–50s local vs peer-fused context and corresponding audio; 50–70s expiry/conflict, link loss and simulated alert; 70–90s frozen leaderboard and actual candidate allocation. If live hardware is unverified, use the clearly labeled offline replay. Actual speaker silence and real sensor provenance remain separate stationary-bench gates.

## Final team handoffs and submission
Lee owns accepted claims, proposal, incentive explanation and submission receipt. Mouchili owns fixed replay and reproducible comparative evidence. Jiajia owns actual approved existing model identity, adapter, measured on-board output and limits. Yanru owns one integrated stage page, six-slide deck, timed rehearsal, hardware readiness/fallback and delivery to Lee.

Official form: https://xsxo494365r.typeform.com/to/HKlPa5UB. Internal target 16:50 China time, deadline 17:00. Public proposal/MVP available. Physical board/RF, external miners, independent holdout, live Testnet and physical/commercial deployment remain blocked. The existence of this document is not a form-submission receipt.

Detailed earlier six-module design: [proposal history](https://github.com/Dropineth/jme/blob/93a521e02b8b0e5545c9dc94c45a28916af9a2df/docs/IDEATHON_SUBMISSION.md).
