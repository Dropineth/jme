"""Actual loopback, synthetic sensor/pose/clock/fault fixtures, no RF or control."""
import math
import secrets
from copy import deepcopy
from dataclasses import replace
from .gates import DOMAINS
from .swarm_link import Transform, Receiver, encode, decode, canonical, exchange
from .edge import step

KINDS=("blocked","clear","duplicate","tamper","wrong_session","expired","future",
       "wrong_frame","stale_transform","wrong_region","outside_roi","source_conflict",
       "event_collision","link_down","withheld","native_alert","wire_overflow",
       "unknown_source","bad_json")

def fixture(domain,kind):
    if domain not in DOMAINS or kind not in KINDS:
        raise ValueError("unknown fixture")
    sid=f"host-{domain}-{kind}"
    session="run-"+secrets.token_hex(16)
    now=5000
    ego=domain+"-ego"
    x={"schema_version":"0.1.0","scenario_id":sid,"agent_id":ego,"agent_type":domain,
       "timestamp_ms":now,"frame_id":"ego-local","pose_m":[0.,0.,0.],"pose_sigma_m":.2,
       "target_region":"ahead","local_p_blocked":.5,"local_visible":False,
       "peer_link_available":kind!="link_down","native_safety_alert":kind=="native_alert",
       "peer_observations":[]}
    source_domains=[d for d in DOMAINS if d!=domain]
    sources=[d+"-peer" for d in source_domains]
    keys={src:secrets.token_bytes(32) for src in sources}
    tf={
        sources[0]:Transform(sources[0]+"-local","ego-local",(2.,0.,0.),math.pi/2,.2,.01,0,10000),
        sources[1]:Transform(sources[1]+"-local","ego-local",(-1.,1.,0.),-math.pi/2,.2,.01,0,10000),
    }
    pos=([0.,-6.,0.],[1.,9.,0.])
    probs=(.08,.12) if kind=="clear" else (.92,.88)
    obs=[{"event_id":f"obs-{i}","source_id":src,"event_type":"region_obstruction",
          "frame_id":src+"-local","region_id":"ahead","observed_at_ms":now-100,
          "valid_until_ms":now+1000,"p_blocked":probs[i],"position_m":pos[i],
          "position_sigma_m":.3} for i,src in enumerate(sources)]
    def wrap(m,sequence=0,session_id=session):
        return encode(m,session_id=session_id,scenario_id=sid,receiver_id=ego,
                      sequence=sequence,key=keys[m["source_id"]])
    expected=2; reason=None
    if kind=="expired": obs[0]["valid_until_ms"]=now;expected=1;reason="freshness"
    if kind=="future": obs[0]["observed_at_ms"]=now+1;expected=1;reason="freshness"
    if kind=="wrong_frame": obs[0]["frame_id"]="unregistered";expected=1;reason="frame"
    if kind=="stale_transform":
        tf[sources[0]]=replace(tf[sources[0]],valid_until_ms=now);expected=1;reason="frame"
    if kind=="wrong_region": obs[0]["region_id"]="other";expected=1;reason="region"
    if kind=="outside_roi": obs[0]["position_m"]=[100.,0.,0.];expected=1;reason="roi"
    if kind=="event_collision": obs[1]["event_id"]=obs[0]["event_id"];expected=0
    batches=[[wrap(m)] for m in obs]
    if kind=="duplicate": batches[0].append(batches[0][0]);reason="duplicate"
    if kind=="tamper":
        e=decode(batches[0][0]);e["observation"]["p_blocked"]=.01
        batches[0][0]=canonical(e);expected=1;reason="authentication"
    if kind=="wrong_session":
        batches[0]=[wrap(obs[0],session_id="old-session")];expected=1;reason="context"
    if kind=="source_conflict":
        m={**obs[0],"p_blocked":.01};batches[0].append(wrap(m));expected=1;reason="conflict"
    if kind=="link_down": expected=0;reason="link_unavailable"
    if kind=="withheld": batches[0]=[];expected=1
    if kind=="wire_overflow":
        batches=[batches[0]*12,batches[1]*12];expected=0;reason="wire_budget"
    if kind=="unknown_source": del keys[sources[0]];expected=1;reason="unknown_source"
    if kind=="bad_json": batches[0]=[b'{"x":1,"x":2}'];expected=1;reason="malformed"
    rx=Receiver(x,session,keys,tf)
    return rx,batches,expected,reason

def run_case(domain,kind):
    receiver,batches,expected,reason=fixture(domain,kind)
    x,stats=exchange(receiver,batches)
    if stats["transport_missing"]!=0:
        raise RuntimeError(f"unexpected host transport loss: {x['scenario_id']}")
    if stats["accepted_observations"]!=expected:
        raise RuntimeError(f"wrong eligible count: {x['scenario_id']} {stats}")
    if reason and not stats["ingress_reasons"].get(reason):
        raise RuntimeError(f"missing expected rejection {reason}: {x['scenario_id']}")
    if kind=="wire_overflow" and not stats["budget_failed"]:
        raise RuntimeError("wire budget was not enforced")
    base=step({**x,"peer_observations":[]},"local_only")
    basic=step(x,"basic_fusion")
    fused=step(x,"uncertainty_fusion")
    if any(r["status"]!="OK" for r in (base,basic,fused)):
        raise RuntimeError(f"valid normalized input rejected: {x['scenario_id']}")
    if kind=="native_alert" and any(r["decision"]["audio_policy"]!="MUTE" for r in (base,basic,fused)):
        raise RuntimeError("native alert lost precedence")
    if expected==0 and not x["native_safety_alert"] and fused["decision"]["audio_policy"]!="DUCK":
        raise RuntimeError("unknown state did not degrade")
    if kind=="blocked" and not fused["decision"]["p_blocked"]>base["decision"]["p_blocked"]:
        raise RuntimeError("blocked fixture did not fuse")
    if kind=="clear" and not fused["decision"]["p_blocked"]<base["decision"]["p_blocked"]:
        raise RuntimeError("clear fixture did not fuse")
    return {"scope":"synthetic_host_loopback","case_id":x["scenario_id"],"domain":domain,
            "peer_domains":[d for d in DOMAINS if d!=domain],"fault":kind,
            "expected_accepted":expected,"expected_rejection":reason,
            "intentionally_withheld":int(kind=="withheld"),
            **stats,"local_p":base["decision"]["p_blocked"],
            "basic_p":basic["decision"]["p_blocked"],
            "fused_p":fused["decision"]["p_blocked"],
            "audio_policy":fused["decision"]["audio_policy"],
            "native_alert":x["native_safety_alert"],"pass":True}

def run():
    rows=[run_case(domain,kind) for domain in DOMAINS for kind in KINDS]
    return {"suite":"host-loopback-v0.3","scope":"synthetic_host_loopback",
            "transport":"IPv4 UDP 127.0.0.1; separately spawned peer processes",
            "limitations":"Generated observations; preconfigured relative transforms; shared synthetic clock; no RF, camera, GNSS, real hardware or vehicle/UAV control.",
            "cases":len(rows),"passed":sum(r["pass"] for r in rows),
            "sent_datagrams":sum(r["sent_datagrams"] for r in rows),
            "received_datagrams":sum(r["received_datagrams"] for r in rows),
            "received_bytes":sum(r["received_bytes"] for r in rows),
            "transport_missing":sum(r["transport_missing"] for r in rows),
            "intentionally_withheld":sum(r["intentionally_withheld"] for r in rows),
            "sender_processes":sum(r["sender_processes"] for r in rows),
            "rows":rows}

if __name__=="__main__":
    import json
    print(json.dumps(run(),indent=2,allow_nan=False))
