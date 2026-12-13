# SwarmBench v0.2 candidate — start here

The original v0.1 prototype is preserved. For Mouchili’s delivered heterogeneous-swarm upgrade, read:

1. `docs/MOUCHILI_V0.2.md` — scope, design, actual results and limitations.
2. `docs/PRIVATE_EVALUATION_V0.2.md` — public/private evidence protocol.
3. `docs/ISOLATION_V0.2.md` — subprocess boundary and threat model.
4. `contract_v2.json` — candidate configuration; scoring weights unchanged.

Quick verification:

```sh
python3 -m unittest discover -s tests -v
python3 -m swarmbench.validator_v2 --public-seed 42 --per-domain 8 --out /tmp/v0.2_public.json
```

Delivered evidence in `evidence/v0.2_results.json` covers 72 public and 72 private synthetic cases. Private seed, labels and per-case rows are not included. No real hardware, physical agent, network service or blockchain interaction is claimed.
