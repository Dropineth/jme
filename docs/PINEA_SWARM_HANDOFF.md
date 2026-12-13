# JME — Jiajia + Mouchili joint bench, competition freeze preserved

Official MVP: `release/ideathon-20261213`, exact SHA `1215c44b5ea8dec04b68338c6370d2729e4fc65f`. [Official CI archive](https://github.com/Dropineth/jme/actions/runs/49076969663/artifacts/16659848717), SHA256 737b3a7ebd375bed7c572c14bac1c9f6c1588f860775395ca3b3d85275d22032. The latest development main has merged PRs #8 and #9, but their scores and new contracts do not replace the official evidence.

The new **offline bench helper** is an additive engineering tool. It loads only the pinned original ZIP, verifies internal checksums and recalculates every before/after music command from Mouchili's normalized input using the unchanged bridge. No engine implementation, model weights or music recordings are stored in the public repository.

## Mouchili -> Jiajia -> Yanru -> Lee
- Mouchili supplies the exact archive, normalized local request, eligible peer packets, scenario-relative timestamps, and context provenance. The clear case changes from .5/DUCK to .02378646/NORMAL with two accepted observations. Keep independent v0.2.1 results separate.
- Jiajia supplies the already-developed, explicitly authorized local engine, exact component hashes, local Python adapter and runtime. No retraining. The adapter consumes `jme-music-command-0.1` and produces a separately inspectable PCM16 WAV and `jme-music-receipt-0.1`. No source or weights in public GitHub.
- Yanru receives ten fixed commands and, after validation, ten corresponding WAV captures plus report. One deterministic local JSON handoff is primary; live devices only after measured rehearsal. Do not relabel replay as live.
- Lee checks the manifest, frozen case identities, report scope and actual limitations. Validator scoring remains P/F/A/E 40/25/20/15; the music output test is independent and never changes the leaderboard.

## Local run
```sh
python -m swarmbench.pinea_handoff prepare --ci-zip /local/official-ci.zip --out /local/new-commands
python -m swarmbench.pinea_handoff run --ci-zip /local/official-ci.zip --manifest /local/model-manifest.json --engine-root /local/approved-engine --adapter /local/adapter.py --out /local/new-captures
```
Both output paths must be new. Python invokes the locally supplied trusted adapter without a shell, with arguments `--command <json> --receipt <json> --capture <wav> --manifest <json> --engine-root <dir>`. The adapter must produce both files, bind the receipt to the command, and report the same model ID and digest. Receipt timestamps use the fixed scenario clock; process wall time is measured separately. This is a deterministic offline file render, not a realtime command/expiry measurement. The runner checks decoded PCM, nonzero unclipped generation and zero PCM for the simulated MUTE case, and rechecks component digests after the run. Diagnostic CI fixtures are not music evidence.

Model manifest: schema `jme-local-engine-manifest-0.1`, model_id (safe identifier), runtime (declared version), identity_scope (`REFERENCE_ENGINE_ONLY` or `OWNER_DECLARED_APPROVED`), components (relative local file -> SHA256 mapping), model_sha256 (SHA256 of canonical sorted compact ASCII JSON of components). Hash every file required to identify the approved engine, not just one arbitrary file. The manifest is a local declaration, not a remote attestation.

## Physical P0 still required
1. Jiajia verifies actual board/host OS and the approved model/runtime. Wire actual camera/IMU cues through the existing bridge's DEVICE_REPORTED mode, distinguishing water proxy, motion proxy, actual telemetry vs unknown, simulated driver load; no invented sensor readings.
2. Mouchili independently checks normalized observations and timestamp/transform validity. Never send unknown or stale coordinate frames into the fusion engine. If radio is unavailable, use the fixed replay.
3. Jiajia and Yanru independently measure sensor-to-output response, actual audible changes and physical stop/mute/expiry on a stationary bench. The local renderer must implement its own alert/stop and timeout guard, independent of the offline helper; a 4 s rendered file does not establish 1 s live command validity. No actuation of real vehicles/robots/UAVs.
4. Both provide Lee the actual model version/digest, evidence location, failure status and fallback mode. Do not publish proprietary artifacts, credentials or private sensor data. The official submission remains the frozen proposal/MVP even if real hardware is unavailable.
