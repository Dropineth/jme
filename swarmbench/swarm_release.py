"""Build isolated swarm transport and production-gate evidence."""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path
from .swarm_bench import run as run_link, KINDS
from .v2 import run as replay
from .weight_intent import prepare
from .pilot_journal import Journal

ROOT=Path(__file__).resolve().parents[1]

def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n",encoding="utf-8")

def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("dist-swarm"))
    out=p.parse_args().out.resolve();out.mkdir(parents=True,exist_ok=False)
    rev=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()
    if os.getenv("GITHUB_SHA") and os.environ["GITHUB_SHA"]!=rev:
        raise SystemExit("commit mismatch")
    tests=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],
                         cwd=ROOT,capture_output=True,text=True,timeout=120)
    log=tests.stdout+tests.stderr;(out/"tests.txt").write_text(log,encoding="utf-8")
    match=re.search(r"Ran (\d+) tests",log)
    if tests.returncode or not match: raise SystemExit("tests failed; no release manifest")
    link=run_link()
    if link["passed"]!=link["cases"] or link["transport_missing"]!=0 or link["cases"]!=3*len(KINDS):
        raise SystemExit("host transport gate")
    report=replay(42)
    if not all(r["eligible"] for r in report["results"]):
        raise SystemExit("trusted replay failed")
    intent=prepare(report,rev)
    run_id="host-"+secrets.token_hex(12)
    db=out/"journal.sqlite"
    with Journal(db) as j:
        for row in link["rows"]:
            if j.append(run_id,row)!="APPENDED": raise RuntimeError("unexpected replay")
        operations=j.summary(run_id);j.checkpoint()
    with Journal(db) as j:
        if j.summary(run_id)!=operations: raise RuntimeError("durability check")
        j.checkpoint()
    write(out/"host_loopback.json",link)
    write(out/"scoring_replay.json",report)
    write(out/"weight_intent.json",intent)
    write(out/"operations.json",operations)
    for suffix in ("-wal","-shm"):
        if Path(str(db)+suffix).exists(): raise RuntimeError("journal not fully closed")
    files=["tests.txt","host_loopback.json","scoring_replay.json","weight_intent.json","operations.json","journal.sqlite"]
    digests={f:hashlib.sha256((out/f).read_bytes()).hexdigest() for f in files}
    manifest={"release":"jme-swarm-0.3-candidate","commit":rev,"scope":"synthetic_host_loopback_and_public_replay",
              "tests_passed":int(match.group(1)),"link_cases":link["cases"],"link_cases_passed":link["passed"],
              "sender_processes":link["sender_processes"],"sent_datagrams":link["sent_datagrams"],
              "received_datagrams":link["received_datagrams"],"unexpected_transport_missing":link["transport_missing"],
              "intentionally_withheld":link["intentionally_withheld"],"replay_cases":report["cases"],
              "weight_status":intent["status"],"weight_submit":intent["submit"],"journal_reopened_verified":True,
              "admission":{"L3_simulation_and_software":"PASS",
                           "L4_host_transport_rehearsal":"PASS","L4_physical_board_and_RF":"BLOCKED",
                           "L5_offline_weight_handoff":"PASS","L5_live_testnet_and_open_miners":"BLOCKED",
                           "L6_shadow_evidence_rehearsal":"PASS","L6_authorized_physical_pilot":"BLOCKED",
                           "L7_operational_reporting_rehearsal":"PASS","L7_commercial_service":"NOT_ADMITTED"},
              "files":digests}
    write(out/"manifest.json",manifest)
    digests["manifest.json"]=hashlib.sha256((out/"manifest.json").read_bytes()).hexdigest()
    (out/"SHA256SUMS").write_text("".join(f"{d}  {f}\n" for f,d in digests.items()),encoding="utf-8")
    print(json.dumps(manifest,indent=2))

if __name__=="__main__": main()
