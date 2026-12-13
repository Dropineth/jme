"""JME integration boundary for the team's EXISTING music engine.

No model weights, generator, device I/O or actuator control. This module emits
bounded, expiring application commands and checks adapter-reported receipts.
An actual renderer must enforce MUTE/expiry independently of this helper.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from .edge import step
from .gates import exact, finite, ident, ms, require, sanitize_peers, validate_request
from .swarm_link import canonical

CUE_FIELDS=set("mode observed_at_ms valid_until_ms weather motion speed_mps driver_load".split())
COMMAND_FIELDS=set("schema scenario_id issued_at_ms expires_at_ms cues fusion audio_policy generate command_id".split())
FUSION_FIELDS=set("p_blocked uncertainty accepted_peers native_safety_alert validator_audio_policy".split())
RECEIPT_FIELDS=set("schema command_id engine_mode model_id model_sha256 applied_policy status rendered_pcm_frames pcm_sha256 acknowledged_at_ms".split())
POLICIES=("NORMAL","DUCK","MUTE")
# Demonstration clock budget, not a physical driving safety deadline.
MAX_CONTEXT_AGE_MS=1000

def sha256(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def is_digest(v):
    return type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)

def pair(v,values,bases):
    exact(v,{"value","basis"},"cue")
    require(v["value"] in values and v["basis"] in bases,"invalid cue")
    require((v["value"]=="unknown")== (v["basis"]=="UNKNOWN"),"unknown cue must remain unknown")

def validate_cues(c):
    exact(c,CUE_FIELDS,"context cues")
    require(c["mode"] in ("SYNTHETIC_REPLAY","DEVICE_REPORTED"),"cue mode")
    require(ms(c["observed_at_ms"]) and ms(c["valid_until_ms"]) and c["observed_at_ms"]<c["valid_until_ms"],"cue time")
    pair(c["weather"],("clear","rain","wind","tunnel","unknown"),("SIMULATED","WATER_PROXY","VISUAL_CUE","UNKNOWN"))
    require(c["weather"]["basis"]!="WATER_PROXY" or c["weather"]["value"]=="rain","water is only a rain proxy")
    pair(c["motion"],("still","walking","moving","unknown"),("SIMULATED","IMU_PROXY","UNKNOWN"))
    pair(c["driver_load"],("normal","high","unknown"),("SIMULATED","UNKNOWN"))
    speed=c["speed_mps"]
    exact(speed,{"value","basis"},"speed cue")
    require(speed["basis"] in ("SIMULATED","VEHICLE_TELEMETRY_REPORTED","UNKNOWN"),"speed source")
    require((speed["value"] is None and speed["basis"]=="UNKNOWN") or
            (speed["basis"]!="UNKNOWN" and finite(speed["value"],0,100)),"invalid speed; never infer from handheld motion")
    if c["mode"]=="SYNTHETIC_REPLAY":
        require(speed["basis"]!="VEHICLE_TELEMETRY_REPORTED","synthetic replay cannot claim telemetry")
    return c

def make_command(x,cues,now_ms):
    """Use a fresh, normalized swarm request from the existing V0.3 interface.

    The separate music presentation cue envelope does not change Miner I/O or
    scoring. Reported sensor provenance is not independently authenticated.
    """
    validate_request(x);validate_cues(cues)
    require(ms(now_ms) and x["timestamp_ms"]<=now_ms<x["timestamp_ms"]+MAX_CONTEXT_AGE_MS,
            "stale or future local state")
    require(cues["observed_at_ms"]<=now_ms<cues["valid_until_ms"] and
            now_ms-cues["observed_at_ms"]<MAX_CONTEXT_AGE_MS,"stale or future cues")
    fresh=deepcopy(x);fresh["timestamp_ms"]=now_ms
    peers=sanitize_peers(fresh)
    result=step(fresh)
    require(result["status"]=="OK","edge decision rejected")
    d=result["decision"]
    app=d["audio_policy"]
    if cues["driver_load"]["value"]=="high" and app=="NORMAL":
        app="DUCK"  # simulated application behavior only, never a driver diagnosis
    if fresh["native_safety_alert"]: app="MUTE"
    expiry=min(x["timestamp_ms"]+MAX_CONTEXT_AGE_MS,cues["valid_until_ms"],
               cues["observed_at_ms"]+MAX_CONTEXT_AGE_MS,
               *[m["valid_until_ms"] for m in peers])
    payload={"schema":"jme-music-command-0.1","scenario_id":x["scenario_id"],
             "issued_at_ms":now_ms,"expires_at_ms":expiry,"cues":deepcopy(cues),
             "fusion":{"p_blocked":d["p_blocked"],"uncertainty":d["uncertainty"],
                       "accepted_peers":len(peers),"native_safety_alert":fresh["native_safety_alert"],
                       "validator_audio_policy":d["audio_policy"]},
             "audio_policy":app,"generate":app!="MUTE"}
    command={**payload,"command_id":sha256(payload)}
    return validate_command(command)

def validate_command(c):
    exact(c,COMMAND_FIELDS,"music command")
    require(c["schema"]=="jme-music-command-0.1" and ident(c["scenario_id"]),"command identity")
    require(ms(c["issued_at_ms"]) and ms(c["expires_at_ms"]) and
            0<c["expires_at_ms"]-c["issued_at_ms"]<=MAX_CONTEXT_AGE_MS,"command window")
    validate_cues(c["cues"])
    require(c["cues"]["observed_at_ms"]<=c["issued_at_ms"]<c["expires_at_ms"]<=c["cues"]["valid_until_ms"] and
            c["expires_at_ms"]<=c["cues"]["observed_at_ms"]+MAX_CONTEXT_AGE_MS,"cue/command window mismatch")
    f=c["fusion"];exact(f,FUSION_FIELDS,"fusion")
    require(finite(f["p_blocked"],0,1) and finite(f["uncertainty"],0,1),"invalid fusion")
    require(type(f["accepted_peers"]) is int and 0<=f["accepted_peers"]<=64 and
            type(f["native_safety_alert"]) is bool,"invalid fusion state")
    require(c["audio_policy"] in POLICIES and f["validator_audio_policy"] in POLICIES,"policy")
    require(type(c["generate"]) is bool and c["generate"]==(c["audio_policy"]!="MUTE"),"generation policy")
    rank={"NORMAL":0,"DUCK":1,"MUTE":2}
    require(rank[c["audio_policy"]]>=rank[f["validator_audio_policy"]],"cannot weaken validator policy")
    require(not f["native_safety_alert"] or c["audio_policy"]=="MUTE","native alert precedence")
    require(c["cues"]["driver_load"]["value"]!="high" or c["audio_policy"]!="NORMAL","high-load demo gate")
    require(is_digest(c["command_id"]) and c["command_id"]==sha256({k:v for k,v in c.items() if k!="command_id"}),"command digest")
    return c

def mock_receipt(command):
    """Explicit test double, does NOT generate PCM or run the music model."""
    validate_command(command)
    return {"schema":"jme-music-receipt-0.1","command_id":command["command_id"],
            "engine_mode":"MOCK_RECEIPT","model_id":"interface-test-double",
            "model_sha256":None,"applied_policy":command["audio_policy"],"status":"APPLIED",
            "rendered_pcm_frames":0,"pcm_sha256":None,"acknowledged_at_ms":command["issued_at_ms"]}

def verify_receipt(command,receipt,now_ms):
    validate_command(command);exact(receipt,RECEIPT_FIELDS,"music receipt")
    require(receipt["schema"]=="jme-music-receipt-0.1" and receipt["command_id"]==command["command_id"],"receipt binding")
    require(ms(now_ms) and ms(receipt["acknowledged_at_ms"]) and
            command["issued_at_ms"]<=receipt["acknowledged_at_ms"]<=now_ms<command["expires_at_ms"],"expired or future receipt")
    require(receipt["status"]=="APPLIED" and receipt["applied_policy"]==command["audio_policy"],"receipt policy")
    require(ident(receipt["model_id"]),"model ID")
    n=receipt["rendered_pcm_frames"]
    require(type(n) is int and 0<=n<=2**31-1,"PCM frames")
    if receipt["engine_mode"]=="MOCK_RECEIPT":
        require(n==0 and receipt["pcm_sha256"] is None and receipt["model_sha256"] is None,"mock cannot claim model or audio evidence")
        evidence="MOCK_ONLY"
    elif receipt["engine_mode"]=="ENGINE_REPORTED":
        require(is_digest(receipt["model_sha256"]),"declared model digest")
        if command["generate"]:
            require(n>0 and is_digest(receipt["pcm_sha256"]),"missing reported audio output")
        else:
            require(n==0 and receipt["pcm_sha256"] is None,"MUTE must not report generated PCM")
        evidence="SELF_REPORTED_NOT_INDEPENDENTLY_VERIFIED"
    else:
        raise ValueError("unknown engine mode")
    return {"status":"INTERFACE_PASS","command_id":command["command_id"],"engine_evidence":evidence,
            "applied_policy":receipt["applied_policy"],"hardware_admission":"BLOCKED","production_admission":"BLOCKED"}

def read(path):
    p=Path(path)
    require(p.is_file() and p.stat().st_size<=65536,"input file size")
    return json.loads(p.read_text(encoding="utf-8"))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("prepare");a.add_argument("request");a.add_argument("cues");a.add_argument("--now-ms",type=int,required=True)
    a=sub.add_parser("verify");a.add_argument("music_command");a.add_argument("receipt");a.add_argument("--now-ms",type=int,required=True)
    args=p.parse_args()
    try:
        r=make_command(read(args.request),read(args.cues),args.now_ms) if args.command=="prepare" else verify_receipt(read(args.music_command),read(args.receipt),args.now_ms)
        print(json.dumps(r,indent=2,allow_nan=False));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError):
        print(json.dumps({"status":"REJECTED","requested_audio_policy":"MUTE","physical_mute_verified":False,"production_admission":"BLOCKED"}))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
