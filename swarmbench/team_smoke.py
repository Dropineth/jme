"""Joint integration rehearsal: real host loopback and a mock music adapter.

Does not run the team's existing model, synthesize PCM, or access physical
devices. Preserves the existing validator contract.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
from .swarm_bench import fixture
from .swarm_link import exchange
from .music_bridge import make_command, mock_receipt, verify_receipt
from .v2 import run as replay
from .weight_intent import prepare

ROOT=Path(__file__).resolve().parents[1]

def cues(kind,now=5000):
    return {"mode":"SYNTHETIC_REPLAY","observed_at_ms":now,"valid_until_ms":now+1000,
            "weather":{"value":"rain" if kind=="clear" else "clear","basis":"WATER_PROXY" if kind=="clear" else "SIMULATED"},
            "motion":{"value":"walking" if kind!="link_down" else "still","basis":"SIMULATED"},
            "speed_mps":{"value":None,"basis":"UNKNOWN"},
            "driver_load":{"value":"unknown","basis":"UNKNOWN"}}

def run():
    rows=[]
    for kind in ("clear","blocked","expired","source_conflict","link_down","native_alert"):
        rx,batches,expected,_=fixture("vehicle",kind)
        state,stats=exchange(rx,batches)
        if stats["transport_missing"] or stats["accepted_observations"]!=expected:
            raise RuntimeError("host transport/observation gate: "+kind)
        now=state["timestamp_ms"]
        context=cues(kind,now)
        local={**state,"peer_observations":[]}
        before=make_command(local,context,now)
        after=make_command(state,context,now)
        receipt=mock_receipt(after)
        verified=verify_receipt(after,receipt,now)
        if kind=="clear":
            if not (after["fusion"]["p_blocked"]<before["fusion"]["p_blocked"] and
                    before["audio_policy"]=="DUCK" and after["audio_policy"]=="NORMAL"):
                raise RuntimeError("collaborative clear fixture did not improve context")
        if kind=="native_alert" and (after["audio_policy"]!="MUTE" or after["generate"]):
            raise RuntimeError("alert priority failed")
        if kind=="link_down" and after["audio_policy"]!="DUCK":
            raise RuntimeError("unknown fallback failed")
        rows.append({"case":kind,"scope":"SYNTHETIC_HOST_AND_MOCK_INTERFACE",
                     "transport":stats,"input":state,"cues":context,
                     "local_command":before,"fused_command":after,"receipt":receipt,
                     "verification":verified,"pass":True})
    return rows

def dump(p,value):
    p.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("dist-team"))
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    sha=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,check=True).stdout.strip()
    if os.getenv("GITHUB_SHA") and os.environ["GITHUB_SHA"]!=sha:
        raise SystemExit("commit binding failed")
    rows=run()
    report=replay(42)
    if not all(r["eligible"] for r in report["results"]):
        raise SystemExit("validator gate failed")
    intent=prepare(report,sha)
    dump(out/"integration_cases.json",rows)
    dump(out/"sample_request.json",rows[0]["input"])
    dump(out/"sample_cues.json",rows[0]["cues"])
    dump(out/"sample_music_command.json",rows[0]["fused_command"])
    dump(out/"sample_mock_receipt.json",rows[0]["receipt"])
    dump(out/"validator_replay.json",report)
    dump(out/"weight_intent.json",intent)
    manifest={"commit":sha,"scope":"synthetic_host_and_mock_music_interface",
              "integration_cases":len(rows),"passed":sum(r["pass"] for r in rows),
              "udp_sent":sum(r["transport"]["sent_datagrams"] for r in rows),
              "udp_received":sum(r["transport"]["received_datagrams"] for r in rows),
              "validator_cases":report["cases"],"weight_submit":intent["submit"],
              "actual_music_model_executed":False,"pcm_generated":False,
              "admission":{"software_handoff":"PASS","real_music_model_adapter":"BLOCKED",
                           "physical_board_and_audio":"BLOCKED","live_testnet":"BLOCKED","physical_operation":"NOT_ADMITTED"}}
    dump(out/"manifest.json",manifest)
    sums={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.iterdir())}
    (out/"SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n,h in sums.items()),encoding="utf-8")
    print(json.dumps(manifest,indent=2))

if __name__=="__main__": main()
