"""Mock-only Pinea/embedded I/O boundary. No device access, network or actuation."""
import argparse
import json
from pathlib import Path
from .gates import validate_request,sanitize_peers
from .v2 import guarded
from .policies import POLICIES

def step(x,policy="uncertainty_fusion"):
    try:
        validate_request(x)
        y=guarded(POLICIES[policy])(x)
        gain={"NORMAL":.05,"DUCK":.012,"MUTE":0.}[y["audio_policy"]]
        return {"mode":"MOCK_REPLAY","status":"OK","accepted_peers":len(sanitize_peers(x)),
                "decision":y,"simulated_gain":gain}
    except (ValueError,KeyError,TypeError,OverflowError):
        return {"mode":"MOCK_REPLAY","status":"REJECTED","accepted_peers":0,
                "decision":None,"simulated_gain":0.}

def main():
    parser=argparse.ArgumentParser(description="Mock replay adapter; no hardware")
    parser.add_argument("request",type=Path)
    parser.add_argument("--policy",choices=tuple(POLICIES),default="uncertainty_fusion")
    args=parser.parse_args()
    try:
        if args.request.stat().st_size>65536:
            raise ValueError("request too large")
        x=json.loads(args.request.read_text())
        out=step(x,args.policy)
    except (OSError,ValueError):
        out=step(None,args.policy)
    print(json.dumps(out,allow_nan=False))
    return int(out["status"]!="OK")

if __name__=="__main__":
    raise SystemExit(main())
