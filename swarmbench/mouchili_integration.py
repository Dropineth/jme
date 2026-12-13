"""Mouchili v0.2.1 integration candidate: trusted synthetic reference only.

Original code lives in contrib/mouchili_v02 and is not modified. This module
does not accept arbitrary miner code, real hardware, or on-chain operations.
"""
import argparse
import gzip
import hashlib
import hmac
import json
import math
import os
import re
import subprocess
from copy import deepcopy
from pathlib import Path
from random import Random

from contrib.mouchili_v02.swarmbench.schema_v2 import validate_request, validate_output
from contrib.mouchili_v02.swarmbench.scenarios_v2 import build_v2
from contrib.mouchili_v02.swarmbench.policies_v2 import POLICIES_V2, eligible_v2
from contrib.mouchili_v02.swarmbench.validator_v2 import (
    CFG2, evaluate_core, assign_rewards, run_v2,
)
from contrib.mouchili_v02.swarmbench.isolation_v2 import run_reference_isolated

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "contrib" / "mouchili_v02"
DOMAINS = ("vehicle", "tunnel_robot", "uav")
WEIGHTS = {"P": .40, "F": .25, "A": .20, "E": .15}
CONTRACT = "0.2.1-integration-candidate"
_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}\Z")

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def identifier(x):
    return isinstance(x, str) and _ID.fullmatch(x) is not None

def finite(x, limit):
    return type(x) in (float, int) and math.isfinite(x) and abs(x) <= limit

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def verify_snapshot():
    checks = []
    for manifest in ("CHECKSUMS.sha256", "CHECKSUMS_V0.2.sha256"):
        for line in (SNAPSHOT / manifest).read_text().splitlines():
            expected, rel = line.split(None, 1)
            rel = rel.strip()
            path = (SNAPSHOT / rel).resolve()
            require(path.is_relative_to(SNAPSHOT), "snapshot path")
            if rel == "evidence/v0.2_results.json":
                raw = gzip.decompress(path.with_suffix(".json.gz").read_bytes())
            else:
                raw = path.read_bytes()
            require(sha256(raw) == expected, "snapshot digest mismatch: " + rel)
            checks.append(rel)
    require(len(checks) == 34 and len(set(checks)) == 34, "snapshot manifest coverage")
    return checks

def original_evidence():
    raw = gzip.decompress((SNAPSHOT / "evidence/v0.2_results.json.gz").read_bytes())
    require(sha256(raw) == "da96d490545adb383c56d58eaba81f10020606414a5dee131fb35e2d0a6cfb46", "evidence digest")
    report = json.loads(raw)
    def audit_private(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                require(k not in {"seed", "scenario_id", "case_key", "rows", "errors", "blocked", "truth"}, "private row or seed")
                audit_private(v)
        elif isinstance(obj, list):
            for v in obj:
                audit_private(v)
    audit_private(report["private"])
    return report

def verify_original_replay(reported):
    actual = run_v2(public_seed=42, per_domain=8)
    require(actual["weights"] == WEIGHTS == reported["weights"], "weights changed")
    for group, old in reported["public"]["groups"].items():
        new = actual["public"]["groups"][group]
        require(new["cases"] == old["cases"], "case coverage")
        for a, b in zip(new["results"], old["results"]):
            require(a["name"] == b["name"] and a["eligible"] and b["eligible"], "reference eligibility")
            for metric in ("P", "F", "A"):
                require(math.isclose(a["metrics"][metric], b["metrics"][metric], rel_tol=1e-9, abs_tol=1e-9), "original P/F/A mismatch")
            if group == "overall":
                require(a["rows"] == b["rows"], "original case rows changed")
    return actual

def _opaque(key, kind, scope, value):
    return kind + "-" + hmac.new(key, canonical([kind, scope, value]), hashlib.sha256).hexdigest()[:24]

def build_reviewed(seed=42, per_domain=8):
    """Independent balanced labels, opaque per-case IDs, paired loss profiles.

    The source synthetic sensor distributions are symmetric around 0.5.
    Complementing all local/peer probabilities when the independently shuffled
    label differs preserves those distributions and the paired loss fixture.
    This is a public development suite, not an independent real-world dataset.
    """
    require(type(seed) is int and type(per_domain) is int and 2 <= per_domain <= 1000 and per_domain % 2 == 0, "seed or balanced case count")
    xs, ys = build_v2(seed, per_domain, "public")
    key = hashlib.sha256(canonical(["jme-review-v021", seed])).digest()
    labels_by_case = {}
    for domain in DOMAINS:
        cases = sorted({ys[x["scenario_id"]]["case_key"] for x in xs if x["agent_type"] == domain})
        labels = [0] * (len(cases)//2) + [1] * (len(cases)//2)
        Random(int.from_bytes(hmac.new(key, canonical(["labels", domain]), hashlib.sha256).digest(), "big")).shuffle(labels)
        labels_by_case.update(zip(cases, labels))
    output, truth = [], {}
    for original in xs:
        x = deepcopy(original)
        old_sid = x["scenario_id"]
        old = ys[old_sid]
        y = labels_by_case[old["case_key"]]
        flip = y != old["blocked"]
        if flip:
            x["local_p_blocked"] = round(1 - x["local_p_blocked"], 4)
            for m in x["peer_observations"]:
                m["p_blocked"] = round(1 - m["p_blocked"], 4)
        remap = lambda kind, value: _opaque(key, kind, old_sid, value)
        x["scenario_id"] = remap("s", old_sid)
        x["agent_id"] = remap("a", x["agent_id"])
        x["frame_id"] = remap("f", x["frame_id"])
        for a in x["team"]:
            a["agent_id"] = remap("a", a["agent_id"])
            a["frame_id"] = remap("f", a["frame_id"])
        for tf in x["frame_transforms"]:
            tf["source_frame"] = remap("f", tf["source_frame"])
            tf["target_frame"] = remap("f", tf["target_frame"])
        for m in x["peer_observations"]:
            m["event_id"] = remap("e", m["event_id"])
            m["source_id"] = remap("a", m["source_id"])
            m["origin_id"] = remap("a", m["origin_id"])
            m["frame_id"] = remap("f", m["frame_id"])
        z = prepare_request(x)
        no_evidence = not z["local_visible"] and not eligible_v2(z)
        audio = "MUTE" if x["native_safety_alert"] else ("DUCK" if y or no_evidence else "NORMAL")
        truth[x["scenario_id"]] = {"blocked": y, "audio_policy": audio,
             "domain": x["agent_type"], "loss_profile": old["loss_profile"],
             "case_key": _opaque(key, "pair", "evaluator-only", old["case_key"])}
        output.append(x)
    Random(int.from_bytes(hmac.new(key, b"case-order", hashlib.sha256).digest(), "big")).shuffle(output)
    require(len(truth) == len(output), "ID collision")
    return output, truth

def prepare_request(request):
    """Bound the JSON interface, bind direct sources to a trusted roster.

    Roster membership is NOT cryptographic identity. The v0.3 transport
    authenticates only its controlled fixture keys; field identities require PKI.
    """
    require(type(request) is dict and len(request) == 18, "request shape")
    for name, max_items in (("team", 8), ("frame_transforms", 8), ("peer_observations", 64)):
        require(type(request.get(name)) is list and len(request[name]) <= max_items, name + " budget")
    require(len(canonical(request)) <= 65536, "request size")
    require(len(canonical(request["peer_observations"])) <= CFG2["limits"]["peer_wire_bytes_per_case"], "peer wire budget")
    validate_request(request)
    x = deepcopy(request)
    for k in ("agent_id", "frame_id", "scenario_id", "target_region", "network_profile"):
        require(identifier(x[k]), "invalid identifier")
    require(all(finite(v, 1e6) for v in x["pose_m"] + x["target_position_m"]) and finite(x["pose_sigma_m"], 1000), "ego numeric bounds")
    require(x["timestamp_ms"] <= 2**53-1, "clock bound")
    roster = {a["agent_id"]: a for a in x["team"]}
    require(len(roster) == len(x["team"]) and len({a["frame_id"] for a in x["team"]}) == len(x["team"]), "duplicate roster identity/frame")
    require(all(identifier(a["agent_id"]) and identifier(a["frame_id"]) for a in x["team"]), "invalid roster ID")
    require(roster.get(x["agent_id"]) == {"agent_id": x["agent_id"], "agent_type": x["agent_type"], "frame_id": x["frame_id"]}, "ego roster binding")
    frames = {a["frame_id"] for a in x["team"] if a["agent_id"] != x["agent_id"]}
    registered = set()
    for tf in x["frame_transforms"]:
        require(tf["source_frame"] in frames and tf["target_frame"] == x["frame_id"] and tf["source_frame"] not in registered, "transform registry")
        require(all(finite(v, 1e6) for v in tf["translation_m"]) and finite(tf["yaw_rad"], math.pi) and finite(tf["sigma_m"], 1000), "transform bounds")
        registered.add(tf["source_frame"])
    direct = []
    for m in x["peer_observations"]:
        require(all(identifier(m[k]) for k in ("event_id","source_id","origin_id","event_type","frame_id","region_id")), "message ID")
        require(all(finite(v, 1e6) for v in m["position_m"]) and finite(m["position_sigma_m"], 1000), "message bounds")
        require(all(m[k] <= 2**53-1 for k in ("observed_at_ms","valid_until_ms","delivered_at_ms")), "message clock bound")
        member = roster.get(m["source_id"])
        if (member is not None and m["source_id"] != x["agent_id"] and m["source_id"] == m["origin_id"]
                and member["frame_id"] == m["frame_id"] and m["frame_id"] in registered):
            direct.append(m)
    x["peer_observations"] = direct
    return x

def checked(policy):
    require(policy in POLICIES_V2, "approved reference only")
    def predict(request):
        x = prepare_request(request)
        peers = eligible_v2(x) if policy != "local_only" else []
        y = POLICIES_V2[policy](x)
        validate_output(y, x)
        sources = y["fused_state"]["source_ids"]
        allowed = {x["agent_id"]} | {m["source_id"] for m in peers}
        require(set(sources) <= allowed and len(sources) == len(set(sources)) and x["agent_id"] in sources, "output source binding")
        require(not y["outgoing_messages"], "receive-only application")
        require(not x["native_safety_alert"] or y["audio_policy"] == "MUTE", "native alert precedence")
        if not x["local_visible"] and not peers:
            # This changes the trusted reference policy only in the new candidate.
            y["fused_state"]["status"] = "unknown"
            y["uncertainty"] = 1.0
            if not x["native_safety_alert"]:
                y["audio_policy"] = "DUCK"
        return y
    return predict

def step(request, policy="uncertainty_fusion"):
    """Read-only synthetic adapter for Pinea and UI integration tests."""
    try:
        y = checked(policy)(request)
        return {"scope":"synthetic_context_adapter","contract":CONTRACT,"status":"OK",
                "decision":y,"audio_policy":y["audio_policy"],
                "simulated_gain":{"NORMAL":.05,"DUCK":.012,"MUTE":0.}[y["audio_policy"]]}
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return {"scope":"synthetic_context_adapter","contract":CONTRACT,"status":"REJECTED",
                "decision":None,"audio_policy":"MUTE","simulated_gain":0.}

def bridge_receiver(receiver, source_types):
    """Adapt already authenticated/normalized v0.3 HOST FIXTURE observations.

    Distinct aliases for peer frames plus identity transforms avoid a second
    geometric conversion. delivered_at_ms is the synthetic decision timestamp,
    not an actual RF measurement. Never export receiver keys.
    """
    from .swarm_link import Receiver
    require(isinstance(receiver, Receiver), "fixture receiver required")
    x, stats = receiver.finish()
    require(type(source_types) is dict and set(source_types) == set(receiver.keys), "fixture roster required")
    require(all(identifier(k) and v in (*DOMAINS, "infrastructure") for k,v in source_types.items()), "fixture source types")
    require(x["agent_id"] not in source_types and len(source_types) <= 7, "fixture self/roster")
    team = [{"agent_id":x["agent_id"],"agent_type":x["agent_type"],"frame_id":x["frame_id"]}]
    transforms, aliases = [], {}
    for idx,(src,typ) in enumerate(sorted(source_types.items())):
        frame = "normalized-peer-" + str(idx)
        require(frame != x["frame_id"], "frame alias collision")
        aliases[src] = frame
        team.append({"agent_id":src,"agent_type":typ,"frame_id":frame})
        transforms.append({"source_frame":frame,"target_frame":x["frame_id"],
                           "translation_m":[0.,0.,0.],"yaw_rad":0.,"sigma_m":0.})
    peers = []
    for m in x["peer_observations"]:
        require(m["frame_id"] == x["frame_id"] and m["source_id"] in aliases, "unbound normalized input")
        peers.append({**m,"origin_id":m["source_id"],"frame_id":aliases[m["source_id"]],
                      "delivered_at_ms":x["timestamp_ms"]})
    request = {**x,"schema_version":"0.2.0","target_position_m":list(receiver.target_center),
               "team":team,"frame_transforms":transforms,"network_profile":"host-fixture","peer_observations":peers}
    validate_request(request)
    return request, stats

def evaluate_reviewed(seed):
    xs,ys = build_reviewed(seed)
    groups={"overall":xs}
    groups.update({"domain_"+d:[x for x in xs if x["agent_type"]==d] for d in DOMAINS})
    groups.update({"loss_"+str(n):[x for x in xs if x["network_profile"]=="loss_"+str(n)] for n in (0,30,50)})
    output={}
    for name, cases in groups.items():
        local_bs=sum((x["local_p_blocked"]-ys[x["scenario_id"]]["blocked"])**2 for x in cases)/len(cases)
        results=[evaluate_core(p,checked(p),cases,ys,local_bs,local=p=="local_only") for p in POLICIES_V2]
        require(all(r["eligible"] and len(r["rows"])==len(cases) for r in results),"reviewed replay eligibility")
        all_zero=assign_rewards(results)
        # Aggregate public group metrics; retain overall public rows for audit.
        if name!="overall":
            results=[{k:v for k,v in r.items() if k not in ("rows","errors")} for r in results]
        output[name]={"cases":len(cases),"local_bs":local_bs,"all_zero_reward":all_zero,"results":results}
    return {"contract":CONTRACT,"scope":"public_synthetic_development","seed":seed,"weights":WEIGHTS,"groups":output,
            "chain_submission":False,"private_evaluation":"NOT_RUN"}

def run_host_bridge():
    from .swarm_bench import fixture
    from .swarm_link import exchange
    rows=[]
    for domain in DOMAINS:
        for kind in ("blocked","clear","link_down","native_alert","tamper","source_conflict"):
            rx,batches,expected,_=fixture(domain,kind)
            registry={s:s.split("-peer")[0] for s in rx.keys}
            _,stats=exchange(rx,batches)
            request,_=bridge_receiver(rx,registry)
            result=step(request)
            require(stats["transport_missing"]==0 and stats["accepted_observations"]==expected,"host transport evidence")
            require(result["status"]=="OK","bridge decision")
            accepted=len(result["decision"]["fused_state"]["source_ids"])-1
            require(accepted==expected,"bridge source count")
            if kind=="native_alert":
                require(result["audio_policy"]=="MUTE","bridge alert")
            if kind=="link_down":
                require(result["audio_policy"]=="DUCK","bridge unknown")
            rows.append({"domain":domain,"fault":kind,"transport":stats,"adapter":result})
    return {"scope":"synthetic_host_loopback_bridge","cases":len(rows),"rows":rows}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("dist-mouchili"))
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    checks=verify_snapshot()
    original=original_evidence()
    replay=verify_original_replay(original)
    reviewed=[evaluate_reviewed(42),evaluate_reviewed(137)]
    bridge=run_host_bridge()
    xs,_=build_v2(42,8,"public")
    probe=next(x for x in xs if x["peer_observations"])
    isolated=run_reference_isolated("basic_fusion",probe,timeout_ms=2000)
    require(isolated.get("ok") and isolated["output"]==POLICIES_V2["basic_fusion"](probe),"approved worker parity")
    def write(name,obj):
        (out/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
    write("original_public_replay.json",replay)
    write("reviewed_public_42.json",reviewed[0])
    write("reviewed_public_137.json",reviewed[1])
    write("transport_bridge.json",bridge)
    old_groups={s:{g:{"cases":v["cases"],"results":[{k:x[k] for k in ("name","score","metrics","brier")} for x in v["results"]]} for g,v in original[s]["groups"].items()} for s in ("public","private")}
    write("original_contributor_aggregates.json",{"status":"HISTORICAL_PRIVATE_NOT_INDEPENDENTLY_RERUN","groups":old_groups})
    rev=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()
    files={f.name:sha256(f.read_bytes()) for f in sorted(out.iterdir())}
    manifest={"contract":CONTRACT,"commit":rev,"original_snapshot_checks":len(checks),
              "original_public_PFA_and_rows":"MATCH","original_private":"NOT_INDEPENDENTLY_RERUN",
              "reviewed_public_cases":sum(r["groups"]["overall"]["cases"] for r in reviewed),
              "host_bridge_cases":bridge["cases"],"approved_worker_parity":"PASS",
              "admission":{"software_integration":"PASS","external_miners":"BLOCKED",
               "new_private_holdout":"NOT_RUN","physical_hardware":"BLOCKED","live_testnet":"BLOCKED",
               "commercial":"NOT_ADMITTED"},"files":files}
    write("manifest.json",manifest)
    files["manifest.json"]=sha256((out/"manifest.json").read_bytes())
    (out/"SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n,h in files.items()))
    print(json.dumps(manifest,indent=2))

if __name__=="__main__":
    main()
