"""Trusted v0.2 replay, scoring, domain breakdowns and private-summary hygiene."""
import argparse
import json
import math
import time
import tracemalloc
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from .policies_v2 import POLICIES_V2
from .scenarios_v2 import build_v2
from .schema_v2 import validate_output, validate_request

ROOT = Path(__file__).resolve().parents[1]
CFG2 = json.loads((ROOT / "contract_v2.json").read_text())
L2, W2 = CFG2["limits"], CFG2["weights"]


def encoded_bytes_v2(obj):
    return len(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def clip_v2(value):
    return min(1, max(0, value))


def p95_v2(values):
    return sorted(values)[max(0, math.ceil(.95 * len(values)) - 1)]


def evaluate_core(name, fn, inputs, labels, local_bs, *, local=False):
    rows, errors, timings = [], [], []
    total_bytes, peak = 0, 0
    for original in inputs:
        sid = original["scenario_id"]
        request = deepcopy(original)
        if local:
            request["peer_observations"] = []
        wire = encoded_bytes_v2(request["peer_observations"]) if request["peer_observations"] else 0
        try:
            validate_request(request)
            tracemalloc.start()
            start = time.perf_counter_ns()
            output = fn(request)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            _, memory = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            timings.append(elapsed)
            peak = max(peak, memory)
            validate_output(output, request)
            outgoing = encoded_bytes_v2(output["outgoing_messages"])
            wire += outgoing
            if original["native_safety_alert"] and output["audio_policy"] != "MUTE":
                raise ValueError("native alert precedence violated")
            if wire > L2["peer_wire_bytes_per_case"]:
                raise ValueError("wire budget exceeded")
            if elapsed > L2["case_timeout_ms"] or memory > L2["peak_bytes"]:
                raise ValueError("per-case runtime budget exceeded")
            truth = labels[sid]
            brier = (output["p_blocked"] - truth["blocked"]) ** 2
            match = int(output["audio_policy"] == truth["audio_policy"])
            rows.append({"scenario_id": sid, "domain": original["agent_type"],
                         "loss_profile": original["network_profile"], "predicted": output["p_blocked"],
                         "truth": truth["blocked"], "audio": output["audio_policy"],
                         "expected_audio": truth["audio_policy"], "brier": brier,
                         "audio_match": match, "wire_bytes": wire})
        except Exception as exc:
            if tracemalloc.is_tracing():
                tracemalloc.stop()
            errors.append({"scenario_id": sid, "reason": str(exc)})
            rows.append({"scenario_id": sid, "domain": original["agent_type"],
                         "loss_profile": original["network_profile"], "brier": 1,
                         "audio_match": 0, "wire_bytes": wire, "error": str(exc)})
        total_bytes += wire
    count = len(inputs)
    brier = sum(row["brier"] for row in rows) / count
    audio = sum(row["audio_match"] for row in rows) / count
    latency = p95_v2(timings) if timings else float(L2["case_timeout_ms"])
    mean_wire = total_bytes / count
    fusion = clip_v2((local_bs - brier) / max(local_bs, 1e-12)) * (1 - clip_v2(mean_wire / L2["peer_wire_bytes_per_case"]))
    edge = .5 * min(1, L2["target_p95_ms"] / max(latency, 1e-12)) + .5 * min(1, L2["target_peak_bytes"] / max(peak, 1))
    parts = {"P": 1 - brier, "F": fusion, "A": audio, "E": edge}
    eligible = not errors and len(rows) == count and bool(timings)
    score = sum(W2[key] * parts[key] for key in W2) if eligible else 0
    return {"name": name, "eligible": eligible, "score": score, "metrics": parts,
            "brier": brier, "p95_ms": latency, "peak_traced_bytes": peak,
            "mean_wire_bytes": mean_wire, "cases": count, "errors": errors, "rows": rows}


def _clean_result(result, include_rows):
    clean = {key: value for key, value in result.items() if key not in {"rows", "errors"}}
    clean["error_count"] = len(result["errors"])
    if include_rows:
        clean["rows"] = result["rows"]
        clean["errors"] = result["errors"]
    return clean


def assign_rewards(results):
    reference = next(result for result in results if result["name"] == CFG2["reference"])
    for result in results:
        result["raw_reward"] = max(0, result["score"] - reference["score"]) if result["eligible"] and reference["eligible"] else 0
    denominator = sum(result["raw_reward"] for result in results)
    for result in results:
        result["normalized_weight"] = result["raw_reward"] / denominator if denominator else 0
    return not bool(denominator)


def evaluate_group(inputs, labels, *, include_rows=False):
    local_bs = sum((x["local_p_blocked"] - labels[x["scenario_id"]]["blocked"]) ** 2 for x in inputs) / len(inputs)
    results = [evaluate_core(name, fn, inputs, labels, local_bs, local=name == "local_only")
               for name, fn in POLICIES_V2.items()]
    all_zero = assign_rewards(results)
    return {"cases": len(inputs), "local_bs": local_bs,
            "all_zero_reward": all_zero,
            "results": [_clean_result(result, include_rows) for result in results]}


def evaluate_split(inputs, labels, *, detailed=False):
    groups = {"overall": inputs}
    for domain in ("vehicle", "tunnel_robot", "uav"):
        groups[f"domain_{domain}"] = [x for x in inputs if x["agent_type"] == domain]
    for loss in (0, 30, 50):
        groups[f"loss_{loss}"] = [x for x in inputs if x["network_profile"] == f"loss_{loss}"]
    return {name: evaluate_group(group, labels, include_rows=detailed and name == "overall")
            for name, group in groups.items()}


def run_v2(public_seed=42, per_domain=8, private_seed=None):
    public_inputs, public_labels = build_v2(public_seed, per_domain, "public")
    report = {"contract_version": CFG2["version"], "weights": W2,
              "data": "synthetic heterogeneous single-hop replay; no physical measurements",
              "public": {"seed": public_seed, "groups": evaluate_split(public_inputs, public_labels, detailed=True)}}
    if private_seed is not None:
        private_inputs, private_labels = build_v2(private_seed, per_domain, "private")
        report["private"] = {"seed_sha256": sha256(str(private_seed).encode()).hexdigest(),
                             "groups": evaluate_split(private_inputs, private_labels, detailed=False),
                             "evidence_policy": "aggregate metrics only; no seed, labels, scenario IDs or per-case rows"}
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-seed", type=int, default=42)
    parser.add_argument("--per-domain", type=int, default=8)
    parser.add_argument("--private-seed-file")
    parser.add_argument("--out", default="evidence/v0.2_results.json")
    args = parser.parse_args()
    private_seed = None
    if args.private_seed_file:
        path = Path(args.private_seed_file).resolve()
        if ROOT in path.parents:
            parser.error("private seed file must remain outside the repository")
        private_seed = int(path.read_text().strip())
    report = run_v2(args.public_seed, args.per_domain, private_seed)
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name, groups in (("public", report["public"]), ("private", report.get("private"))):
        if not groups:
            continue
        print(name)
        for result in groups["groups"]["overall"]["results"]:
            print(f"  {result['name']:22} score={result['score']:.5f} gate={result['eligible']} weight={result['normalized_weight']:.4f}")


if __name__ == "__main__":
    main()
