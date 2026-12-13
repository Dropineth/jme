# JME swarm workstream — L3 to L7, v0.3 candidate

**Owner:** Mouchili (swarm intelligence), with Lee (interface/incentives), Jiajia (Pinea observation/audio), and Yanru (embedded test/demo).
This independent public competition project uses synthetic observations only. Do not import proprietary projects, private holdouts, secret keys or personal data. Preserve the frozen 0.1.0 application contract and 40/25/20/15 weights.

## Reproduce
Run from an isolated checkout:
```sh
python -m unittest discover -s tests -v
python -m swarmbench.swarm_release --out dist-swarm
(cd dist-swarm && sha256sum -c SHA256SUMS)
```
The output directory must be new. CI executes the same build, verifies the frozen baseline, and uploads the exact commit-bound artifacts. No new dependency is required.

## L3: causal multi-agent software
- Three ego domains and two other-type peers per case. Real OS UDP loopback with separately spawned peer processes, using generated observations and a shared fixture clock. The signed transport binds run/session, scenario, receiver and source; source keys are ephemeral test keys. Duplicate messages, authenticated source conflicts, event-ID collisions, invalid JSON, stale/future observations, wrong session, wrong region, bad/expired transforms, outside-ROI observations, missing keys, link loss and wire overflow are tested.
- A preconfigured relative 3-D translation + yaw maps source-local positions into the ego-local frame. The first-order uncertainty approximation and 2 m region fixture are **not** real positioning or safety specifications. Unknown or stale registration is rejected, not silently treated as a known transform.
- Reuse existing edge decision and three trusted reference policies. No actuator writes, real alerts, camera capture, RF or actual GNSS-denied localization. Transport tests do not modify the existing reward score. The public score replay and transport fixture are reported separately.

## L4: board-in-loop / radio bench
A portable bench CLI is available for **synthetic** authenticated packets on an explicitly authorized isolated IPv4 LAN. Use two/three test hosts, not an operating vehicle or aircraft. Keep receiver config private; never add it to Git.
```sh
python -m swarmbench.lab_cli --authorized-lab prepare /tmp/jme-lab --domain tunnel_robot
# Terminal 1 / receiver host; use that host's own private IP for a two-host lab.
python -m swarmbench.lab_cli --authorized-lab receive /tmp/jme-lab/receiver.json --host 127.0.0.1 --port 18080
# Terminal 2 / sender host, run both within the bounded receive window.
python -m swarmbench.lab_cli --authorized-lab send /tmp/jme-lab/sender-0.json --host 127.0.0.1 --port 18080
python -m swarmbench.lab_cli --authorized-lab send /tmp/jme-lab/sender-1.json --host 127.0.0.1 --port 18080
```
For separate boards transfer only the appropriate local configuration to each authorized device; sender configs contain pre-signed fixture messages, receiver config contains ephemeral keys. New run = new config. This command does not prove Pinea or radio compatibility. To advance physical L4: Jiajia replaces fixture observation with independently verified Pinea capture; Mouchili measures relative pose and clock uncertainty, actual RF delivery/latency and resource use; Yanru records hardware version, model checksum, offline test and native alert priority. Use physical emergency stop and no control commands from this application. Sign off real field measurements separately; do not treat synthetic constants as thresholds.

## L5: Testnet
Weight handoff recomputes all eligible public-replay rows, truth binding, metric components and the frozen composite score before deriving positive improvement over Basic Fusion. Invalid/missing reference or no improvement = no candidate. UID mapping 101/102/103 is a fixture, not a live metagraph. Export is explicitly non-submittable (no wallet, netuid, SDK transaction or fees). To advance: freeze actual private holdout outside Git, isolate untrusted execution, obtain authorized Testnet environment and wallet, verify SDK version/current metagraph/hotkeys and chain constraints, then independently review signed Testnet receipts. No automatic on-chain calls or registration.

## L6: shadow pilot
The SQLite rehearsal journal rejects conflicting duplicate records, verifies the local hash chain, survives close/reopen, and reports missing/invalid events. It is not externally anchored or signed. Real pilot requires authorized closed-site plan, physical safety risk assessment, read-only shadow integration, independent timestamps and ground truth, calibrated thresholds, operator/stop responsibility, device/firmware and data provenance, and independent review. Do not permit motion or audio-control output based on this test. No pilot admission is granted by the generated manifest.

## L7: operational & commercial acceptance
The rehearsal produces per-domain case counts, missing messages, bytes, host-round p95 and alert mismatch counts; the host round includes process startup and is not RF latency. Actual SLOs, revenue, cost and customer counts remain null. For commercial readiness obtain a scoped signed customer pilot, authorized deployment, tested update/rollback and incident handling, real SLA measurement, operational ownership and invoices. Unit economics: measured service revenue minus measured compute/radio/hardware/support and verification cost; no token emission counted as customer revenue. Do not auto-admit production on synthetic scores.

## Merge gate
Review the additive code and CI artifact; no change to existing application contract. Hardware, live Testnet, open miner, physical pilot and commercial gates remain independently BLOCKED until appropriate evidence. Never report a host test as physical operation.
