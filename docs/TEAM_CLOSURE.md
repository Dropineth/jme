# JME — final team execution / 四人协作合同

Track 1: Build a Subnet. Official judge rubric: Outcome value 30%, incentive design 30%, architecture 20%, execution/demo 20%. Internal validator scoring remains P/F/A/E = 40/25/20/15. Do not confuse them. The existing music model is reported complete by the team; do not rebuild it. The model artifact/version, board compatibility and actual PCM output are not verified in the public repository. Do not publish proprietary weights, source, media, credentials or private datasets. Keep the existing model behind a local adapter, subject to explicit release rights.

**Shared goal:** prove one bounded context task (obstruction probability, uncertainty, policy) becomes more accurate through collaboration and can drive the already-built music engine. Music demonstrates value, not subjective miner reward. One complete task -> contributor -> evaluator -> reward -> application loop.

## Work ownership and acceptance

| Owner | Must do now | Must hand off | Done only when |
|---|---|---|---|
| Lee / architecture & mechanism | Freeze scoring and commodity. Own official six-section proposal and 2–3 anti-gaming cases, allocation example, customer hypothesis. Review claims and final submission. | Give Mouchili task and score contract; give Yanru pitch claims/approved evidence; coordinate the model adapter boundary with Jiajia. | Independent reviewer can compute score/reward from same inputs; public proposal and GitHub URL are readable; all claims match evidence. |
| Mouchili / swarm & validator | Reuse v0.3. Provide a local-only vs basic vs optimized comparison and a second-node example; reject stale/duplicate/conflicting data; output normalized request and validator rows. | Give Jiajia normalized observation/fused request and validity; Lee gets reproducible metrics and reward evidence; Yanru gets clear/blocked/invalid/link-down/native-alert scenes. | Per-case evidence and fixed baseline; actual source of each observation labeled; no unsupported RF or GPS-denied claims. |
| Jiajia / existing music model & edge AI | No new music model. Pin the existing authorized model version/digest/runtime. Implement local adapter consuming jme-music-command-0.1; connect Pinea observation cues to it and return music receipt. | Give Mouchili structured observation and declared provenance; give Yanru runnable local adapter and sound output; Lee gets measured response time, model evidence, limits. | Actual approved model runs on the agreed device/host, changes output when motion/rain proxy or fused state changes; captures actual rendered sound evidence; independently verify native-alert precedence, timeout and unavailable-input fallback. Never confuse water with measured rainfall or handheld motion with car speed. |
| Yanru / integration & pitch | Connect actual board, existing model, second node and display. Keep six-slide 3–4 minute pitch; show score and incentive, not music alone. Maintain offline fallback. | Receive Jiajia's adapter/output, Mouchili's cases/leaderboard, Lee's claims; return recorded demo, timed runbook, failure/backup evidence. | One end-to-end rehearsal with honest provenance; playback and cue changes observed; independent local stop/mute tested in a stationary bench; backup runs without external network. |

Each owner opens an additive PR against the updated main baseline. No changing frozen scoring without joint review. Work on dev/architecture, dev/swarmbench, dev/pinea-edge, dev/embedded-demo or a separate task branch. Review integration together. No live vehicle, aircraft or robot control.

## Interface and immediate model handoff

The new bridge consumes a normalized swarm request (existing contract 0.1.0) and separate presentation cues. It runs the existing edge/fusion policy, then issues a bounded command to the existing model. This DOES NOT replace the music model. No change to the miner I/O or scoring formula.

- Cues mode: SYNTHETIC_REPLAY or DEVICE_REPORTED (declaration, not a physical-evidence certificate).
- Weather: clear/rain/wind/tunnel/unknown, basis SIMULATED/WATER_PROXY/VISUAL_CUE/UNKNOWN. Water is a demo proxy, not meteorological ground truth.
- Motion: still/walking/moving/unknown, basis SIMULATED/IMU_PROXY/UNKNOWN. Speed is separately simulated or reported vehicle telemetry; unknown is null. Driver load is simulated or unknown.
- Times: shared scenario-relative millisecond clock. Cue timestamps and expiries required. Bridge max age 1000 ms is a demo integration budget, not a vehicle safety deadline.
- Command: schema, scenario_id, issued_at_ms, expires_at_ms, cues, fusion (p_blocked, uncertainty, accepted_peers, native_safety_alert, validator_audio_policy), audio_policy, generate, command_id (SHA-256 binding, not authentication).
- Actual model chooses musical content. Must respect NORMAL/DUCK/MUTE, generate flag, command expiry and a separate independent hardware/native-alert gate. Do not treat an adapter response as proof of physical silence. High-load simulated presentation cue may only reduce audio; this does not change validator scoring.
- Receipt: schema=jme-music-receipt-0.1, command_id, engine_mode, model_id, model_sha256, applied_policy, status=APPLIED, rendered_pcm_frames, pcm_sha256, acknowledged_at_ms. MOCK_RECEIPT claims zero frames and no model/audio digest. ENGINE_REPORTED supplies declared model digest and reported audio digest for generated output; the bridge marks it SELF_REPORTED_NOT_INDEPENDENTLY_VERIFIED. Hardware acceptance requires independent actual PCM/output capture and observation.
- Missing/invalid/expired command or receipt: reject and request MUTE; actual renderer must fail closed independently. The bridge is not an actuator/safety certification mechanism.

Run:
```sh
python -m unittest discover -s tests -v
python -m swarmbench.team_smoke --out dist-team
python -m swarmbench.music_bridge prepare dist-team/sample_request.json dist-team/sample_cues.json --now-ms 5000
python -m swarmbench.music_bridge verify dist-team/sample_music_command.json dist-team/sample_mock_receipt.json --now-ms 5000
(cd dist-team && sha256sum -c SHA256SUMS)
```

The smoke suite sends actual loopback messages between processes, makes local/fused music commands, verifies a MOCK receipt, reruns trusted validator and produces a non-submittable weight intent. It generates no sound, loads no model and verifies no physical hardware. The model team can feed real local observation and cue JSON into the same prepare interface, run the existing engine out-of-process and return its receipt. Keep actual model files and output captures in authorized locations; share only permitted proof.

## Competition P0 gate and handoff clock

1. Contract handoff: Lee confirms unchanged scoring; Mouchili supplies normalized input/fixture and baseline.
2. Adapter handoff: Jiajia supplies approved model identifier/digest, runtime, adapter run command, actual output evidence or explicitly MOCK_ONLY; no redesign.
3. Joint bench: Mouchili -> Jiajia -> Yanru. Show motion and water proxy, a peer cue changing context, invalid/expired event rejection and an independent native-alert/mute test. If real hardware is unavailable, use labeled replay and existing proof. Capture timestamped outcomes, not invented latency.
4. Review: Lee checks six-module proposal, incentive and anti-gaming, source links, actual vs synthetic labels. Yanru times the six-slide 3:30 script. Do not wait for L4/L5 physical/Testnet completion to submit Track 1.
5. Internal target 16:50 China time, official deadline 17:00. Submit proposal/MVP and optional deck at https://xsxo494365r.typeform.com/to/HKlPa5UB. Lee owns actual form submission and confirmation. No form is submitted by this code.

## Gate labels
L3 software: current baseline has passed host/synthetic tests. Joint bridge CI must pass for its candidate.
L4 actual Pinea/model and RF: BLOCKED until measured physical bench evidence.
L5 actual Testnet/open miners: BLOCKED; offline score intent is not chain weight submission.
L6 authorized physical pilot: BLOCKED.
L7 commercial service: NOT_ADMITTED.

Team message: We have a model; now integrate it. Lee defines what earns reward, Mouchili proves why collaboration improves context, Jiajia turns that context into actual music, and Yanru makes the mechanism observable. One shared experiment, one scoring contract, one truthful demo.
