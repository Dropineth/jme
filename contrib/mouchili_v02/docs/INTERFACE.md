# SwarmBench — Interface contract v0.1.0

Status: runnable competition reference, pending team review. All data is newly generated synthetic replay. No existing proprietary assets or services are required.

**Owner:** Lee (contract, rules and incentives). **Mouchili:** heterogeneous swarm models and validator. **Jiajia Chen:** Pinea edge perception and audio engine software. **Yanru:** embedded/audio integration, demo and pitch deck.

## Digital commodity and challenge
Predict the probability that a specified local region is obstructed, from the agent's local evidence and the peer observations available at the current time, without internet or GNSS. Vehicles, tunnel robots and UAVs are synthetic application domains, not different subnets. A Pinea adapter may produce an equivalent observation; real hardware is not part of this reference score.

## Miner I/O (one request, one response)
Request: JSON object with `schema_version`, `scenario_id`, `agent_id`, `agent_type` (`vehicle|tunnel_robot|uav`), `timestamp_ms`, `frame_id`, `pose_m` (3 numbers), `pose_sigma_m`, `target_region`, `local_p_blocked` in [0,1], `local_visible`, `peer_link_available`, `native_safety_alert` and `peer_observations` array. Each observation has `event_id`, `source_id`, `event_type`, `frame_id`, `region_id`, `observed_at_ms`, `valid_until_ms`, `p_blocked`, `position_m`, `position_sigma_m`. SI units, scenario-relative integer milliseconds. Unknown coordinates must not be silently mapped; v0.1 rejects unregistered frames. IDs are synthetic labels, not authenticated identities.

Response: JSON object `scenario_id`, `p_blocked` [0,1], `uncertainty` [0,1], `audio_policy` (`NORMAL|DUCK|MUTE`), `outgoing_messages` (empty in this receive-only benchmark). No motor, flight or vehicle commands. No ground truth in request. v0.1 assumes a trusted synthetic source, not authenticated physical evidence.

## Rules and scoring
Each of the 72 balanced synthetic cases is evaluated by each trusted reference implementation. The Validator owns the ground-truth state and the predefined audio policy oracle, separately from miner arguments. Missing/invalid response or any native alert precedence / budget failure disqualifies the evaluation (score=0, reward=0); failures remain in the denominator.

P = 1 - mean((p-y)^2). F = clamp((BS_local-BS_miner)/max(BS_local,1e-12),0,1) × (1-clamp(mean_peer_payload_bytes/8192,0,1)). A = fraction of matches to the predefined audio oracle: MUTE for native alert, DUCK for obstruction or loss of local visibility AND link, NORMAL otherwise. This tests observable policy in synthetic scenarios, not music aesthetics, physical alert audibility or driving safety.

E = 0.5 min(1,1ms/P95 runtime) + 0.5 min(1,65536/peak traced Python bytes). Per-case runtime limit 25ms (checked after a trusted call returns, not a sandbox timeout); peak traced allocation limit 8 MiB; per-case delivered peer JSON payload limit 8192 bytes. Wire-byte proxy excludes radio overhead; E uses local runtime measurements (not RSS/vehicle hardware). Standardize future validator runtime and repeat measurements before competitive use.

S = 0.40P + 0.25F + 0.20A + 0.15E. R = max(0,S-S_basic_fusion) only for eligible candidates and an eligible frozen basic fusion reference. Weights = R/sum(R) if positive; otherwise all zero/no reward in this prototype. No actual token transfers or chain weight submission. Baseline uncertainty/communication cost choices and constants are initial proposed competition parameters, not safety standards.

## Acceptance
The demo must label simulation, reject stale/duplicate/wrong-frame/wrong-region peer events, preserve alert priority, show all cases and reproducible P/F/A from same data. Real radio, real localization, private held-out validation, hardware model deployment, process isolation, anti-sybil controls, cryptographic authentication and Bittensor Testnet integration are subsequent tasks, not claimed delivered. Do not use this project while driving or for physical autonomy.
