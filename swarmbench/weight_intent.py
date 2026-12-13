"""Offline scoring-to-weights handoff. No SDK connection, wallet or extrinsic."""
import hashlib
import math
from .gates import finite, require
from .swarm_link import canonical
from .v2 import build
from .validator import CFG,L,W,encoded_bytes,clip
from .policies import POLICIES

FIXTURE_UIDS={"local_only":101,"basic_fusion":102,"uncertainty_fusion":103}

def close(a,b):
    return finite(a,-1e12,1e12) and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-9)

def allocation(scores,reference,uid_map):
    require(type(scores) is dict and set(scores)==set(uid_map),"mapping coverage")
    require(reference in scores,"missing reference")
    require(all(type(v) is int and 0<=v<=65535 for v in uid_map.values()) and len(set(uid_map.values()))==len(uid_map),"invalid fixture UIDs")
    for score in scores.values():
        require(score is None or finite(score,0,1),"invalid score")
    ref=scores[reference]
    rewards={k:max(0.,v-ref) if v is not None and ref is not None else 0. for k,v in scores.items()}
    total=sum(rewards.values())
    ordered=sorted((uid_map[k],k,r/total) for k,r in rewards.items() if r>0) if total>0 else []
    return {"status":"DRY_RUN_POSITIVE" if ordered else "NO_POSITIVE_CANDIDATE",
            "uids":[a for a,_,_ in ordered],"weights":[w for _,_,w in ordered],
            "candidate_names":[k for _,k,_ in ordered],"raw_rewards":rewards,
            "submit":False}

def prepare(report,commit):
    """Recalculate from known public replay and validate report consistency.
    This is not independent evidence of timing or authorization to emit weights.
    """
    require(type(commit) is str and len(commit)==40 and all(c in "0123456789abcdef" for c in commit),"commit binding")
    require(type(report) is dict and report.get("suite")=="v0.2-public" and report.get("contract_version")==CFG["version"],
            "report contract")
    require(report.get("reference")==CFG["reference"],"reference binding")
    n=report.get("cases")
    require(type(n) is int and n%3==0 and 6<=n<=3000 and type(report.get("seed")) is int,"case count or seed")
    inputs,labels=build(report["seed"],n//3)
    xs={x["scenario_id"]:x for x in inputs}
    local_bs=sum((x["local_p_blocked"]-labels[x["scenario_id"]]["blocked"])**2 for x in inputs)/n
    require(close(report.get("local_bs"),local_bs),"local baseline")
    results=report.get("results")
    require(type(results) is list and len(results)==len(POLICIES),"candidate count")
    scores={}
    for r in results:
        require(type(r) is dict and r.get("name") in POLICIES and r["name"] not in scores,"candidate identity")
        name=r["name"]; rows=r.get("rows")
        require(type(rows) is list and len(rows)==n and r.get("cases")==n and type(r.get("eligible")) is bool,"case coverage")
        require(all(type(row) is dict for row in rows),"row format")
        ids=[row.get("scenario_id") for row in rows]
        require(all(type(sid) is str for sid in ids) and len(set(ids))==n and set(ids)==set(xs),"missing or duplicate case")
        require(type(r.get("errors")) is list,"error list")
        if not r["eligible"]:
            require(r.get("score")==0,"ineligible score")
            scores[name]=None
            continue
        require(not r["errors"],"eligible candidate with errors")
        bs_sum=0.;hits=0;wire_total=0
        for row in rows:
            sid=row["scenario_id"];x=xs[sid];y=labels[sid]
            p=row.get("predicted");a=row.get("audio")
            require(not row.get("error") and finite(p,0,1) and a in CFG["audio_states"],"invalid eligible row")
            require(row.get("domain")==x["agent_type"] and type(row.get("truth")) is int and row["truth"]==y["blocked"]
                    and row.get("expected_audio")==y["audio_policy"],"truth binding")
            require(not x["native_safety_alert"] or a=="MUTE","alert precedence")
            bs=(p-y["blocked"])**2;hit=int(a==y["audio_policy"])
            wire=encoded_bytes(x["peer_observations"]) if name!="local_only" and x["peer_observations"] else 0
            require(wire<=L["peer_wire_bytes_per_case"] and row.get("wire_bytes")==wire
                    and close(row.get("brier"),bs) and row.get("audio_match")==hit,"row metrics")
            bs_sum+=bs;hits+=hit;wire_total+=wire
        bs=bs_sum/n;mean_wire=wire_total/n;latency=r.get("p95_ms");peak=r.get("peak_traced_bytes")
        require(finite(latency,0,L["case_timeout_ms"]) and type(peak) is int and 0<=peak<=L["peak_bytes"],"runtime budget")
        parts={"P":1-bs,"F":clip((local_bs-bs)/max(local_bs,1e-12))*(1-clip(mean_wire/L["peer_wire_bytes_per_case"])),
               "A":hits/n,"E":.5*min(1,L["target_p95_ms"]/max(latency,1e-12))+.5*min(1,L["target_peak_bytes"]/max(peak,1))}
        require(type(r.get("metrics")) is dict and set(r["metrics"])==set(W) and all(close(r["metrics"][k],v) for k,v in parts.items()),
                "metric recomputation")
        score=sum(W[k]*parts[k] for k in W)
        require(close(r.get("score"),score) and close(r.get("brier"),bs) and close(r.get("mean_wire_bytes"),mean_wire),"score recomputation")
        scores[name]=score
    require(set(scores)==set(POLICIES),"policy coverage")
    intent=allocation(scores,CFG["reference"],FIXTURE_UIDS)
    return {"schema":"jme-weight-intent-0.1","mode":"OFFLINE_FIXTURE_ONLY","commit":commit,
            "report_sha256":hashlib.sha256(canonical(report)).hexdigest(),"contract_version":CFG["version"],
            "reference":CFG["reference"],"fixture_uid_map":FIXTURE_UIDS,"network":None,"netuid":None,
            "chain_admission":"BLOCKED","reason":"No live metagraph, approved Testnet identity, private holdout or external miner sandbox.",
            **intent}
