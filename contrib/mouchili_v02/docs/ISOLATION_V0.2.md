# v0.2 miner-isolation boundary

## Delivered boundary

`swarmbench/isolation_v2.py` launches only the approved in-repository JSON worker in a fresh POSIX process group. It provides:

- a hard wall-clock timeout followed by `SIGKILL` to the process group;
- CPU-address-space, output-file-size and file-descriptor resource limits;
- JSON stdin/stdout with strict request and response validation in the worker;
- a minimal environment without inherited credentials;
- deterministic `PYTHONHASHSEED=0` for the worker.

The direct benchmark runner remains a **trusted reference runner**. It is used for deterministic policy development and is not represented as an adversarial miner sandbox.

## Not delivered

There is no seccomp profile, network namespace, filesystem jail, container/VM, immutable root filesystem, syscall filter, authenticated miner identity, anti-Sybil mechanism or cryptographic evidence attestation. Stdout limits are enforced through file-size limits and checked reads; runtime and memory remain host-measured approximations.

Outgoing messages are schema-validated and byte-counted but are not relayed. Multi-hop delivery, loop suppression, origin attestation and deadline delivery require a separate protocol version and benchmark.

## Competition rule

Do not execute arbitrary miner packages in the trusted runner. Before accepting external submissions, place each submission inside an independently reviewed container or VM with no network, a read-only root, explicit CPU/memory/PID limits and no validator secrets. Private labels and seeds must remain outside that environment.

No real vehicle, UAV, robot, radio, Pinea, wallet, chain or Testnet operation is part of this boundary.
