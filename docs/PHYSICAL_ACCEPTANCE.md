# Final acceptance: existing music engine, not a new model

Use the shared task contract in TEAM_CLOSURE.md. No proprietary model, capture, credentials, or private holdout belong in this public repository.

The adapter must deliver a fresh command-bound receipt and a separately captured PCM16 WAV. A local reviewer supplies the approved model manifest digest, checks command time on the common scenario clock, and runs:

```sh
python -m swarmbench.pcm_evidence command.json receipt.json capture.wav --now-ms 5000 --expected-model-sha256 <approved-manifest-digest>
```

A passing result confirms the declared model digest and capture-file consistency. For NORMAL/DUCK, the decoded sample digest and frame count must match the receipt and audio must be nonzero and unclipped. For MUTE, there must be no reported generated frames and the captured PCM must be all zero. Neither the receipt nor the file independently attests the model actually ran on Pinea or the speaker was silent. Measure output and alert interruption separately on a stationary bench. Do not operate a vehicle or aircraft with this prototype.

## Evidence handoffs / review gates

- Jiajia: supply authorized existing engine/model artifact identity, versioned local adapter, measured actual audio, cue provenance and real-board compatibility. Do not train another model. Verify expiry/native alert priority separately from renderer generation.
- Mouchili: retain current merged v0.3 and frozen score weights. Any new candidate generator must eliminate label leakage through scenario/agent IDs, index parity, time, visibility or other metadata; test opaque randomized identities, balance, and independent fault randomness. Do not publish or rank an unreviewed holdout. A subprocess timeout must invalidate the affected run, never be silently discarded. Independently measured RF/relative localization is a separate gate.
- Yanru: demonstrate actual audio only if present and verified; otherwise show clearly labeled offline captures or mock/replay. Maintain six slides and a 3:30 runbook. Deliver signed-off evidence, not a claim of live hardware operation based on a file.
- Lee: validate claims, objective metric comparison, candidate weight allocation and the official submission URL. Existing 40/25/20/15 miner scoring is unchanged. Official 30/30/20/20 judging is separate.

No change to the existing bridge's trust assumptions. Host software and local file verification can advance before hardware admission, external miner isolation, Testnet, physical pilot, and commercial deployment. All five latter gates remain blocked until specific evidence is reviewed.
