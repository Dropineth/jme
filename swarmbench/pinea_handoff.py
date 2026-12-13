"""Offline JME handoff runner for a team-supplied, trusted existing engine.

No audio playback, new music model, sensor access or physical control.
The fixture clock is intentionally separate from measured host wall time.
Only the pinned official CI archive is accepted by the competition CLI.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
import zipfile
from copy import deepcopy
from pathlib import Path

from .gates import exact, ident, require, ms
from .music_bridge import canonical, is_digest, make_command, validate_command, read
from .pcm_evidence import verify_capture

FROZEN="1215c44b5ea8dec04b68338c6370d2729e4fc65f"
ARCHIVE_SHA="737b3a7ebd375bed7c572c14bac1c9f6c1588f860775395ca3b3d85275d22032"
NAMES=("clear","blocked","expired","source_conflict","link_down","native_alert")
ARTIFACT_FILES={"integration_cases.json","manifest.json","sample_request.json",
                "sample_cues.json","sample_music_command.json","sample_mock_receipt.json",
                "validator_replay.json","weight_intent.json"}
MANIFEST_FIELDS={"schema","model_id","runtime","identity_scope","components","model_sha256"}

def file_sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()

def dump(path,value):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(value,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")

def load_frozen(archive):
    path=Path(archive)
    require(path.is_file() and path.stat().st_size<=1024*1024,"archive size")
    require(file_sha(path)==ARCHIVE_SHA,"not the official frozen archive")
    with zipfile.ZipFile(path) as z:
        require(len(z.namelist())==len(ARTIFACT_FILES)+1 and
                set(z.namelist())==ARTIFACT_FILES|{"SHA256SUMS"},"archive coverage")
        require(sum(i.file_size for i in z.infolist())<=1024*1024,"expanded size")
        verified=set()
        for line in z.read("SHA256SUMS").decode("ascii").splitlines():
            h,name=line.split(maxsplit=1)
            name=name.strip()
            require(name in ARTIFACT_FILES and name not in verified and is_digest(h),"archive digest list")
            require(hashlib.sha256(z.read(name)).hexdigest()==h,"archive member digest")
            verified.add(name)
        require(verified==ARTIFACT_FILES,"incomplete archive manifest")
        manifest=json.loads(z.read("manifest.json"))
        require(manifest["commit"]==FROZEN and manifest["passed"]==6 and
                manifest["validator_cases"]==72 and manifest["weight_submit"] is False,"frozen evidence")
        return json.loads(z.read("integration_cases.json"))

def make_plan(rows):
    require(type(rows) is list and len(rows)==len(NAMES),"case count")
    by={r["case"]:r for r in rows}
    require(set(by)==set(NAMES),"case coverage")
    plan=[]
    for kind in NAMES:
        r=by[kind];x=r["input"];c=r["cues"];now=x["timestamp_ms"]
        require(c["mode"]=="SYNTHETIC_REPLAY" and r["pass"] is True,"fixture scope")
        # Recompute the command from the exact normalized observations. No second
        # transform and no direct consumption of the independent v0.2.1 schema.
        local={**x,"peer_observations":[]}
        before=make_command(local,c,now)
        after=make_command(x,c,now)
        require(before==r["local_command"] and after==r["fused_command"],"frozen command mismatch")
        plan.append((kind+"-fused",after,"EXACT_FROZEN_COMMAND"))
        if kind=="clear":
            plan.append(("clear-local",before,"EXACT_FROZEN_COMMAND"))
    x=by["clear"]["input"];now=x["timestamp_ms"]
    for name,weather,motion in (("clear-still","clear","still"),("clear-moving","clear","moving"),
                                 ("rain-moving","rain","moving")):
        cue=deepcopy(by["clear"]["cues"])
        cue["weather"]={"value":weather,"basis":"WATER_PROXY" if weather=="rain" else "SIMULATED"}
        cue["motion"]={"value":motion,"basis":"SIMULATED"}
        plan.append((name,make_command(x,cue,now),"DERIVED_SYNTHETIC_CUE"))
    return plan

def model_manifest(path,root):
    manifest=read(path)
    exact(manifest,MANIFEST_FIELDS,"local model manifest")
    require(manifest["schema"]=="jme-local-engine-manifest-0.1" and ident(manifest["model_id"]),
            "model manifest identity")
    require(type(manifest["runtime"]) is str and 0<len(manifest["runtime"])<=128,"runtime")
    require(manifest["identity_scope"] in ("REFERENCE_ENGINE_ONLY","OWNER_DECLARED_APPROVED"),
            "identity scope")
    components=manifest["components"]
    require(type(components) is dict and 1<=len(components)<=64,"component count")
    root=Path(root).resolve(strict=True)
    require(root.is_dir(),"engine root")
    for name,h in components.items():
        require(type(name) is str and 0<len(name)<=256 and is_digest(h),"component declaration")
        rel=Path(name)
        require(not rel.is_absolute() and ".." not in rel.parts,"component path")
        p=(root/rel).resolve(strict=True)
        require(p.is_relative_to(root) and p.is_file(),"component outside root")
        require(file_sha(p)==h,"engine component digest mismatch")
    require(manifest["model_sha256"]==hashlib.sha256(canonical(components)).hexdigest(),
            "manifest digest")
    return manifest

def offline_gate(command,now_ms):
    validate_command(command)
    require(command["cues"]["mode"]=="SYNTHETIC_REPLAY","offline only")
    require(ms(now_ms) and command["issued_at_ms"]<=now_ms<command["expires_at_ms"],"expired or future command")

def run_case(command,now_ms,name,out,adapter,manifest_path,engine_root,expected_model,timeout_s=15):
    # Reject invalid commands before creating any output or invoking the engine.
    offline_gate(command,now_ms)
    require(ident(name),"case identity")
    require(type(timeout_s) in (int,float) and 0<timeout_s<=60,"timeout")
    path=Path(out)/name
    path.mkdir(exist_ok=False)
    command_path=path/"command.json";receipt_path=path/"receipt.json";wav=path/"capture.wav"
    dump(command_path,command)
    started=time.perf_counter_ns()
    # This is a trusted local adapter. No shell, no arbitrary downloaded code.
    # The owner supplies and authorizes both the executable and the model.
    subprocess.run([sys.executable,str(Path(adapter).resolve(strict=True)),
        "--command",str(command_path.resolve()),"--receipt",str(receipt_path.resolve()),
        "--capture",str(wav.resolve()),"--manifest",str(Path(manifest_path).resolve()),
        "--engine-root",str(Path(engine_root).resolve())],check=True,timeout=timeout_s,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    elapsed=(time.perf_counter_ns()-started)/1e6
    receipt=read(receipt_path)
    require(receipt["model_id"]==expected_model["model_id"],"model name mismatch")
    result=verify_capture(command,receipt,wav,now_ms,expected_model["model_sha256"])
    return {"case":name,"command_id":command["command_id"],"audio_policy":command["audio_policy"],
            "p_blocked":command["fusion"]["p_blocked"],"accepted_peers":command["fusion"]["accepted_peers"],
            "offline_process_wall_ms":round(elapsed,3),"result":result}

def run_suite(archive,manifest_path,engine_root,adapter,out):
    rows=load_frozen(archive);plan=make_plan(rows)
    model=model_manifest(manifest_path,engine_root)
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    results=[]
    try:
        for name,c,scope in plan:
            result=run_case(c,c["issued_at_ms"],name,out,adapter,manifest_path,engine_root,model)
            results.append({**result,"input_scope":scope})
        again=next(c for name,c,scope in plan if name=="clear-fused")
        repeat=run_case(again,again["issued_at_ms"],"determinism-repeat",out,adapter,manifest_path,engine_root,model)
        captures={r["case"]:r["result"]["capture"] for r in results}
        require(captures["clear-fused"]["pcm_sha256"]==repeat["result"]["capture"]["pcm_sha256"],
                "fixed deterministic reference replay mismatch")
        require(captures["clear-local"]["pcm_sha256"]!=captures["clear-fused"]["pcm_sha256"],
                "collaborative context output did not change")
        require(captures["clear-still"]["pcm_sha256"]!=captures["clear-moving"]["pcm_sha256"] and
                captures["clear-moving"]["pcm_sha256"]!=captures["rain-moving"]["pcm_sha256"],
                "movement/weather proxy did not change rendered output")
        require(model_manifest(manifest_path,engine_root)==model,"model changed during run")
    except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        dump(out/"FAILURE.json",{"status":"REJECTED","reason":type(exc).__name__,
             "completed_cases":len(results),"hardware_admission":"BLOCKED"})
        raise
    report={"schema":"jme-offline-handoff-evidence-0.1","status":"OFFLINE_CAPTURE_SUITE_PASS",
            "frozen_source":FROZEN,"archive_sha256":ARCHIVE_SHA,"model_id":model["model_id"],
            "model_sha256":model["model_sha256"],"identity_scope":model["identity_scope"],
            "runtime_declared":model["runtime"],"runtime_python":sys.version.split()[0],
            "cases":len(results),"deterministic_repeat":True,"results":results,
            "cue_provenance":"synthetic fixture only",
            "clock":"fixed scenario-relative clock; wall time separately measured",
            "actual_board_verified":False,"physical_mute_verified":False,
            "owner_approval_independently_verified":False,"hardware_admission":"BLOCKED",
            "production_admission":"BLOCKED"}
    dump(out/"report.json",report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_subparsers(dest="verb",required=True)
    prep=a.add_parser("prepare");prep.add_argument("--ci-zip",required=True);prep.add_argument("--out",required=True)
    run=a.add_parser("run");run.add_argument("--ci-zip",required=True);run.add_argument("--manifest",required=True)
    run.add_argument("--engine-root",required=True);run.add_argument("--adapter",required=True);run.add_argument("--out",required=True)
    args=p.parse_args()
    try:
        if args.verb=="prepare":
            plan=make_plan(load_frozen(args.ci_zip));out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
            for name,c,_ in plan: dump(out/(name+".json"),c)
            dump(out/"plan.json",{"source":FROZEN,"archive_sha256":ARCHIVE_SHA,
                                  "cases":[{"name":n,"command_id":c["command_id"],"scope":s} for n,c,s in plan]})
            print(json.dumps({"status":"FROZEN_HANDOFF_READY","cases":len(plan)}))
        else:
            r=run_suite(args.ci_zip,args.manifest,args.engine_root,args.adapter,args.out)
            print(json.dumps({k:v for k,v in r.items() if k!="results"},indent=2))
        return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError,zipfile.BadZipFile,subprocess.SubprocessError):
        print(json.dumps({"status":"REJECTED","hardware_admission":"BLOCKED","production_admission":"BLOCKED"}))
        return 1
if __name__=="__main__": raise SystemExit(main())
