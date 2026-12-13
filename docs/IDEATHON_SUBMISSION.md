# JME — Swarm Intelligence Subnet
**Proof of Intelligence AI Ideathon · Track 1: Build a Subnet · 13 December 2026**

**One-line pitch:** An open market for measurable collaborative perception under limited connectivity, with Journey Music as its first audible application.

Team: Lee (architecture and mechanism), Mouchili / 阿桑 (swarm intelligence and validator), 陈佳佳 / Jiajia Chen (edge AI and generative music), 艳茹 / Yanru (embedded integration and pitch).

This independent competition proposal follows the six modules in the supplied organizer guide. It is a proposed subnet design with a reproducible software MVP; it is not an operating Bittensor subnet, certified vehicle system or physical deployment.

## 1. Introduction — problem and commodity (outcome value, 30%)
A single vehicle, robot or UAV sees only part of its surroundings. Occlusion, GPS denial, intermittent communication and limited edge resources make reliable environmental perception scarce. Centralized cloud inference may be useful when connectivity is reliable, but cannot be a prerequisite for every local decision.

**Commodity: a resource-bounded collaborative context prediction.** Given a target region, local observations and available peer observations at a specified instant, return the probability that the region is obstructed, uncertainty and an application audio-policy decision. An independent validator measures prediction error against ground truth. Scarcity is useful, timely, independently verifiable information that an isolated node cannot obtain, not raw message volume or artificial token scarcity.

Initial customer hypothesis: embedded and automotive infotainment developers want context-aware audio that can operate locally. Journey Music translates motion, visual context, weather cues and fused context into musical parameters; it is an application, not the commodity itself. Autonomous ground robots and UAVs are subsequent perception SDK markets. Customer willingness to pay and actual field efficacy remain to be validated.

## 2. Incentive and mechanism design (30%)
Freeze the contract, task set distribution, resource limits, Basic Fusion reference and evaluation window before evaluation. Score every assigned case, not just selected successes.

For binary ground truth y and predicted p, BS = mean((p-y)^2). With frozen local-only error BS_local and mean received observation bytes b, the implemented v0.1 contract is:
- P = 1 - BS.
- F = clip((BS_local - BS)/max(BS_local, epsilon), 0, 1) * (1 - clip(b/8192, 0, 1)).
- A = fraction of correct NORMAL / DUCK / MUTE policy decisions against a predefined oracle. Subjective musical taste is not scored.
- E = 0.5 * min(1, 1ms / p95_latency) + 0.5 * min(1, 65536 / peak_traced_bytes), with zero denominators guarded.

S_i = 0.40 P + 0.25 F + 0.20 A + 0.15 E.
G_i = 1 only for complete eligible evaluation; otherwise 0.
R_i = G_i * max(0, S_i - S_basic_fusion), provided the reference is valid.
Positive candidate weights w_i = R_i / sum(R_j); no positive candidates means no weight intent. Actual chain weight handling must satisfy the authorized testnet and current Bittensor requirements.

Illustrative calculation only: with baseline score 0.75, candidate X 0.82 and Y 0.79, both eligible, raw improvements 0.07 and 0.04 yield about 63.64% and 36.36% of the positive candidate allocation. An invalid candidate receives no positive weight, regardless of its score. This is not a promise of actual emissions.

**Anti-gaming design:**
- Low-effort constant prediction, benchmark memorization or copied answers: new held-out scenarios, commit model version before challenge, bind predictions to assigned challenge and time, reveal labels only after evaluation closes, include every case, compare with a fixed baseline. The present public synthetic suite cannot establish secret holdout protection.
- Spam, stale, duplicate or conflicting observations: bound data volume, freshness, region and frame checks; reject invalid/conflicting messages. The host MVP tests authenticated synthetic packets with ephemeral keys, not real-world trust or Sybil resistance.
- Validator laziness or collusion: proposed independent validators re-evaluate the same committed artifacts using common rubric, log challenge/model/result digests, cross-check a random audit subset and flag inconsistent scoring before aggregating eligible results. Do not equate stake-weighted agreement with physical truth. No custom on-chain penalty or independent validator deployment is implemented yet.
- Guard against trading perception for unrelated score gains: proposed next contract adds a minimum perception improvement/non-regression gate by domain and uncertainty intervals; it requires joint review and a versioned contract change. Current scores use the frozen composite formula. P and F intentionally both reflect perception benefit; later ablations should test weighting sensitivity.

## 3. Contributor design
Miner submits a versioned fusion-policy artifact; the validator issues a fixed replay challenge. Current runnable MVP evaluates three trusted Python reference policies (Local-only, Basic Fusion, Uncertainty-aware Fusion); arbitrary external code is not admitted.

Input: contract version, scenario/agent ID, agent type, scenario-relative timestamp, local frame and pose uncertainty, target region, local obstruction probability, visibility, link and native-alert flags, peer observations with source/event ID, region/frame, original observation time, expiry, probability, position and position uncertainty.
Output: scenario ID, p_blocked in [0,1], uncertainty in [0,1], audio_policy (NORMAL / DUCK / MUTE), outgoing_messages (empty in the current receive-only task). Current uncertainty is a bounded heuristic, not a calibrated interval.

Frozen prototype limits: 8,192 encoded peer-observation bytes per case, 25 ms measured per-case runtime budget, 8 MiB traced Python allocation budget. These are host-test limits, not a physical real-time deadline or enforceable untrusted sandbox. Actual latency and memory depend on the runtime. No future observations, truth, GPS ground-truth transforms or cloud access during an offline task. Incomplete/invalid cases disqualify a candidate; native alerts must take priority.

The current receive-only task charges the bytes of supplied observations; it does not yet optimize transmission routing. A later causal send/receive task can meter actually transmitted bytes, use loss traces and reward information gain under the same resource budget, with separately versioned evaluation.

## 4. Evaluator design
Use balanced public synthetic vehicle, tunnel-robot and UAV replay fixtures now. Ground-truth labels are separate from policy inputs; the current trusted runner is not an adversarial sandbox. Compare the three reference policies, independently recompute Brier error, score all assigned cases and show the leaderboard. Proposed real competition network: rotate independently acquired authorized clips or sensor replay and withheld labels, randomize scenario IDs, bind dataset/model/code hashes, use a resource-isolated runtime, run fixed evaluation epochs and cross-validator audit samples. Publish aggregate metrics and reproducibility evidence without publishing private labels. Use explicit missing-data and no-positive-weight outcomes.

Evidence:
- V0.2 public replay: 144 synthetic cases (two public seeds), 432 policy evaluations, 27/27 tests. [CI](https://github.com/Dropineth/jme/actions/runs/49070314630).
- V0.3 host transport: 45/45 tests, 57/57 synthetic communication cases across three domains, 111 spawned senders, 183/183 loopback UDP datagrams received, 3 intentionally withheld. [CI](https://github.com/Dropineth/jme/actions/runs/49073920432).
- V0.3 merged [main source](https://github.com/Dropineth/jme/commit/8032dfe7d54e5c2ec11a2d22469533766503342e), [post-merge CI](https://github.com/Dropineth/jme/actions/runs/49074077384). These are synthetic/host software results, not RF, real GNSS-denied navigation, Pinea hardware, independent holdout or safety validation.

## 5. Business logic and market rationale
Open competition is appropriate where different teams can improve the same measurable inference under identical constraints. A centralized model is a legitimate baseline; JME must demonstrate a reproducible advantage, not merely claim decentralization is faster. Deliver signed/reviewed model versions to customers for local execution; the chain never sits on the immediate physical decision path.

Initial go-to-market: license the Journey Music edge SDK and adaptation/integration to embedded and infotainment partners. Expand to collaboration SDK pilots for robotics and UAV developers. Paid model integration, support and enterprise evaluation are hypotheses to test; no current paid customers or verified revenue are claimed. Evaluate willingness to pay via a scoped bench pilot, then a paid contract. Unit economics = collected service/license revenue minus actual compute, validation, integration, hardware, communication and support cost. Emissions are not customer revenue. Stage: reproducible software -> authorized hardware bench -> authorized Testnet and independent validator evaluation -> controlled read-only physical pilot -> commercial service review. No live vehicle or UAV actuation.

## 6. Architecture and workflow
```mermaid
flowchart LR
  A["Owner: fixed task & budget"] --> B["Validator: challenge"]
  B --> C["Miner: local + peer fusion"]
  C --> D["Bounded context prediction"]
  D --> E["Validator: held truth & score"]
  E --> F["Eligibility gate & positive improvement"]
  F --> G["Bittensor candidate weight intent"]
  D --> H["Journey Music: local synthesis"]
  G --> I["Reviewed model update"]
  I --> C
  J["Customer: SDK/service"] --> H
```
Realtime local decisions are distinct from asynchronous benchmark and incentive rounds. Native alert precedence and physical safety are not dependent on chain availability. Model update admission requires independent compatibility/security/safety review; no automatic deployment based on rank.

Run the software MVP from the pinned source checkout:
```sh
python -m unittest discover -s tests -v
python -m swarmbench.swarm_release --out dist-swarm
python -m swarmbench.release --out dist
```
Open dist/index.html offline. See [production handoff](https://github.com/Dropineth/jme/blob/8032dfe7d54e5c2ec11a2d22469533766503342e/docs/SWARM_PRODUCTION.md). Hardware/RF, external miners, Testnet, controlled physical pilot and commercial operation are not admitted.

## Team execution and handoffs
| Owner | Must deliver for the judges | Dependency |
|---|---|---|
| Lee | Six-module proposal, measurable commodity, score/incentive example, anti-gaming, buyer and final submission | Freeze contract with Mouchili; give Yanru narrative and approved claims |
| Mouchili | SwarmBench/validator comparison, one peer observation improves a controlled case, one rejected invalid case, actual CI evidence | Receive structured observation from Jiajia; export fused state/score to Jiajia and Yanru |
| Jiajia Chen | Pinea perception -> structured context -> original real-time music generation, status and actual audio output | Consume Mouchili fused context, supply device output to Yanru; label actual vs simulated inputs |
| Yanru | Embedded integration, six-slide deck, 3–4 minute timed pitch, offline visual/audio fallback | Integrate Jiajia device, Mouchili evidence and Lee mechanism; no unverified claims |

## Six-slide deck / 3:30 run of show
| Time | Slide | Evidence |
|---|---|---|
| 0:00–0:15 | Title, one-line mission, team | Track 1 |
| 0:15–0:45 | Pain, commodity, buyer | What is scarce and objectively valuable? |
| 0:45–1:25 | Mechanism loop | Task -> miner -> validator -> score -> reward -> reviewed model |
| 1:25–1:55 | Anti-gaming & game defense | Memorization/copying, spam/replay and validator audit |
| 1:55–3:00 | Roles, measurable metrics and demo | Pinea movement/water as rain proxy; second node; local vs fusion; reject invalid observation; leaderboard |
| 3:00–3:30 | Business and staged implementation | SDK customer, paid pilot hypothesis, open competition, real next gates |

Keep the live hardware segment short. A water image is a rain proxy, handheld motion is not car speed, and simulated driver states must be labeled. If hardware or network fails, use the clearly labeled offline replay and existing CI evidence; do not misrepresent a replay as a live hardware demo.

## Submission
Official deadline 17:00 China time; internal target 16:50. Official [submission form](https://xsxo494365r.typeform.com/to/HKlPa5UB). Provide project name, team roster, public proposal URL, GitHub MVP and optional PPT/PDF. Check links in a signed-out browser. Proposal is valid for Track 1 without a working prototype, while MVP may earn additional credit. No form submitted by this document. Do not include proprietary project materials, private datasets, keys or unrelated assets in the public submission.
