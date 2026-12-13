# Swarm Intelligence Subnet — independent Ideathon starter

Standalone Python 3.11+ reference, no third-party packages or network required. Four team workstreams: Lee (architecture/incentives), Mouchili (heterogeneous swarms and validation), Jiajia Chen (Pinea edge + audio software), Yanru (embedded integration + demo/deck).

## Run

```sh
python -m unittest discover -s tests -v
python -m swarmbench.validator --seed 42 --per-domain 24 --out evidence/results.json
python demo/build_demo.py
```

Open `demo/index.html` in a browser, even without internet. Select a synthetic scenario, choose a reference policy, and optionally click Start sound (original synthetic tone loop). This is an audio gain demonstration only, not a vehicle safety or production music engine. No real alerts are reproduced. No personal data is collected.

## Structure
- `contract.json`, `docs/INTERFACE.md`: v0.1 frozen candidate definitions; scoring 40/25/20/15.
- `swarmbench/scenarios.py`: public synthetic fixtures, no actual road or mine data.
- `swarmbench/policies.py`: local-only, equal-weight eligible peer fusion, uncertainty/age-weighted fusion.
- `swarmbench/validator.py`: trusted replay runner, score, reward and evidence.
- `tests/`: deterministic checks and failure cases.
- `demo/`: standalone visualization and optional synthesized audio gain demo.
- `evidence/`: this environment's actual run report, not cross-host hardware results.
- `AGENTS.md`, `CODEX_TASK.md`: isolation boundary and next development task.

The heuristic uses a public synthetic data generator, and the complete suite is visible: it is not a private holdout or robust evidence of real-world accuracy. The proof-of-concept labels and sensor reliability assumptions are designed for this illustrative benchmark; score differences are not estimates of safety improvement. Resource data uses Python tracemalloc and wall clock, not physical edge performance. The code runner is for trusted functions only and not an adversarial sandbox. No actual Pinea, vehicle CAN, V2V/V2I, UAV, robot, radio, localization, chain, wallet or Testnet connection is made. No deployment or paid resource was created.

For Codex Cloud: put only this directory in a new isolated private repository or project environment, then start a task with CODEX_TASK.md. Keep private assets and credentials out of the environment. Review the diff and the reported tests before sharing or publishing.
