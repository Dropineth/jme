# Private evaluation protocol v0.2

## Roles

- **Miner-facing repository:** public schema, generator, reference policies, public seed and public evidence.
- **Validator:** keeps the private seed and generated labels outside the miner environment and the competition repository.
- **Publisher:** may release aggregate private metrics and the private seed hash, never the seed, scenario IDs, labels or per-case rows.

## Procedure

1. Generate or receive a high-entropy private seed out-of-band.
2. Store it in an access-controlled file outside the repository. The CLI rejects seed files located inside the repository.
3. Freeze the policy, contract and generator before opening the private seed for evaluation.
4. Run public development tests and benchmark first.
5. Run private evaluation once on the frozen candidate.
6. Publish only `private.seed_sha256`, group-level metrics, pass/fail counts and limitations.
7. If the policy changes, treat the candidate as a new version and use a fresh private seed; do not tune against a previous private result.

## Command

```sh
python3 -m swarmbench.validator_v2 \
  --public-seed 42 --per-domain 8 \
  --private-seed-file /secure/path/outside/repo/private_seed.txt \
  --out evidence/v0.2_results.json
```

## Interpretation boundary

This protocol prevents accidental seed/label publication in the generated evidence. It does not provide cryptographic confidentiality, a secure enclave, an independent dataset or protection against a malicious validator host. A competitive deployment requires separate secret management and an isolated miner runner.
