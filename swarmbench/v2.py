"""V0.2 PUBLIC development suite, not a secret holdout or safety validation."""
from copy import deepcopy
from random import Random
from .gates import DOMAINS, validate_request, sanitize_peers, validate_response
from .policies import POLICIES
from .validator import evaluate, CFG

SUITE="v0.2-public"
def build(seed=42, per_domain=24):
    if type(per_domain) is not int or not 2 <= per_domain <= 1000:
        raise ValueError("per_domain must be 2..1000")
    rng=Random(seed)
    inputs,truth=[],{}
    for domain in DOMAINS:
        labels=[0]*(per_domain//2)+[1]*(per_domain-per_domain//2)
        rng.shuffle(labels)
        for y in labels:
            sid=f"s-{rng.getrandbits(96):024x}"
            now=5000
            native=rng.random()<.12
            connected=rng.random()<.82
            visible=rng.random()<.28
            local=(rng.uniform(.72,.94) if y else rng.uniform(.06,.28)) if visible else rng.uniform(.36,.64)
            peers=[]
            if connected:
                for j in range(3):
                    sigma=rng.choice([.25,.5,1.0,1.5])
                    accurate=rng.random() < {.25:.95,.5:.90,1.0:.80,1.5:.65}[sigma]
                    pos=bool(y) if accurate else not bool(y)
                    m={"event_id":f"e-{rng.getrandbits(96):024x}","source_id":f"{domain}-peer{j}","event_type":"region_obstruction",
                       "frame_id":"shared-local","region_id":"ahead","observed_at_ms":now-100-j*80,
                       "valid_until_ms":now+900,"p_blocked":round(rng.uniform(.70,.94) if pos else rng.uniform(.06,.30),4),
                       "position_m":[8.0,0.0,0.0],"position_sigma_m":sigma}
                    fault=rng.random()
                    if fault<.08:
                        m.update(observed_at_ms=now-2000,valid_until_ms=now)
                    elif fault<.14:
                        m["frame_id"]="unregistered-frame"
                    elif fault<.20:
                        m["region_id"]="opposite"
                    elif fault<.26:
                        m.update(observed_at_ms=now+1,valid_until_ms=now+900)
                    peers.append(m)
                if rng.random()<.22:
                    peers.append(dict(peers[0]))
                if rng.random()<.13:
                    peers.append({**peers[1],"p_blocked":1-peers[1]["p_blocked"]})
                if rng.random()<.13:
                    peers.append({**peers[2],"event_id":f"e-{rng.getrandbits(96):024x}"})
                rng.shuffle(peers)
            x={"schema_version":"0.1.0","scenario_id":sid,"agent_id":f"{domain}-ego","agent_type":domain,
               "timestamp_ms":now,"frame_id":"shared-local","pose_m":[0.,0.,0.],"pose_sigma_m":.2,
               "target_region":"ahead","local_p_blocked":round(local,4),"local_visible":visible,
               "peer_link_available":connected,"native_safety_alert":native,"peer_observations":peers}
            # Synthetic oracle uses separately held label; missing usable observation is uncertainty.
            unknown=not visible and not sanitize_peers(x)
            truth[sid]={"blocked":y,"audio_policy":"MUTE" if native else ("DUCK" if y or unknown else "NORMAL")}
            inputs.append(x)
    rng.shuffle(inputs)
    return inputs,truth

def guarded(fn):
    def predict(x):
        validate_request(x)
        z=deepcopy(x)
        z["peer_observations"]=sanitize_peers(x)
        y=fn(z)
        validate_response(x,y)
        if not x["local_visible"] and not z["peer_observations"] and not x["native_safety_alert"]:
            y["audio_policy"]="DUCK"
        return validate_response(x,y)
    return predict

def rewards(results, reference):
    ref=next((r for r in results if r["name"]==reference),None)
    for r in results:
        r["raw_reward"]=max(0,r["score"]-ref["score"]) if ref and ref["eligible"] and r["eligible"] else 0.
    total=sum(r["raw_reward"] for r in results)
    for r in results:
        r["normalized_weight"]=r["raw_reward"]/total if total else 0.
    return not bool(total)

def run(seed=42,per_domain=24):
    xs,ys=build(seed,per_domain)
    local_bs=sum((x["local_p_blocked"]-ys[x["scenario_id"]]["blocked"])**2 for x in xs)/len(xs)
    rs=[evaluate(name,guarded(fn),xs,ys,local_bs,local=name=="local_only") for name,fn in POLICIES.items()]
    for r in rs:
        r["domains"]={}
        for domain in DOMAINS:
            rows=[a for a in r["rows"] if a["domain"]==domain]
            r["domains"][domain]={"cases":len(rows),"brier":sum(a["brier"] for a in rows)/len(rows),
                "audio_match":sum(a["audio_match"] for a in rows)/len(rows)}
    zero=rewards(rs,CFG["reference"])
    return {"suite":SUITE,"contract_version":CFG["version"],"seed":seed,"cases":len(xs),
        "data":"Public synthetic replay; no physical sensor evidence or secret holdout",
        "local_bs":local_bs,"reference":CFG["reference"],"all_zero_reward":zero,"results":rs,
        "runtime_note":"Trusted Python policies only; actual wall time and traced allocations vary by runtime. No chain submission."}
