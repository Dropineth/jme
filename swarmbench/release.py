"""Generate an offline, simulation-only release bundle from this exact source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from .v2 import build,run
from .edge import step

ROOT=Path(__file__).resolve().parents[1]

def write_json(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n",encoding="utf-8")

def stable(report):
    return [(r["name"],r["brier"],r["metrics"]["P"],r["metrics"]["F"],r["metrics"]["A"],r["rows"]) for r in report["results"]]

def render(report,xs):
    data=json.dumps({"report":report,"inputs":xs},separators=(",",":"),allow_nan=False).replace("</","<\\/")
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JME | SwarmBench v0.2</title><style>
body{font:16px/1.5 system-ui;background:#111e2b;color:#f1f5f9;margin:auto;padding:28px;max-width:1000px}
.card{border:1px solid #4b6474;padding:18px;border-radius:12px;margin:14px 0}h1{font-size:42px;line-height:1.1}small,p{color:#c0d0db}select{padding:10px;font:inherit;max-width:100%}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:9px;border-bottom:1px solid #425a67}.metric{font-size:32px;color:#75e4c0}strong{color:#75e4c0}
</style><h1>JME · Swarm Intelligence Subnet</h1><p>Public synthetic replay across vehicles, tunnel robots and UAVs. No physical device, radio, chain, or real warning. Do not use while driving.</p><div class="card"><h2>Validator leaderboard</h2><table><thead><tr><th>Policy</th><th>Score</th><th>Brier error</th><th>Gate</th></tr></thead><tbody id="table"></tbody></table><small>40% P / 25% F / 20% A / 15% E. E is host-specific.</small></div><div class="card"><h2>Scenario replay</h2><label>Scenario <select id="scenario"></select></label><label> Policy <select id="policy"></select></label><p id="details"></p><div class="metric" id="prediction"></div><p id="audio"></p><p>Audio state is a policy display only; no sound or control output.</p></div><div class="card">Simulation release only. Physical hardware, open miners and chain deployment NOT ADMITTED.</div>
<script>const D="""+data+""";const R=D.report.results,X=D.inputs;const $=id=>document.getElementById(id);
function node(tag,text,parent){const n=document.createElement(tag);n.textContent=text;parent.appendChild(n);return n}
function fmt(n){return Number(n).toFixed(4)}
for(const r of [...R].sort((a,b)=>b.score-a.score)){const tr=node('tr','',$('table'));for(const t of [r.name,fmt(r.score*100),fmt(r.brier),r.eligible?'PASS':'FAIL'])node('td',t,tr);node('option',r.name,$('policy')).value=r.name}
for(const x of X)node('option',x.agent_type+' | '+x.scenario_id,$('scenario')).value=x.scenario_id;
$('policy').value='uncertainty_fusion';
function draw(){const x=X.find(z=>z.scenario_id===$('scenario').value),r=R.find(z=>z.name===$('policy').value),y=r.rows.find(z=>z.scenario_id===x.scenario_id);
$('details').textContent='Link '+(x.peer_link_available?'available':'unavailable')+' | '+x.peer_observations.length+' received packets | native alert flag '+x.native_safety_alert;
$('prediction').textContent='Local '+fmt(x.local_p_blocked)+' → fused '+(y.error?'REJECTED':fmt(y.predicted))+' | synthetic truth '+(y.truth?'blocked':'clear');
$('audio').textContent='Audio policy '+(y.audio||'REJECTED / MUTE')+' | oracle '+(y.expected_audio||'n/a')}
$('scenario').onchange=draw;$('policy').onchange=draw;draw()</script></html>"""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=Path("dist"))
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    # Remove only the old success marker so a failed rebuild cannot reuse it.
    marker=out/"manifest.json"
    marker.unlink(missing_ok=True)
    tests=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=ROOT,capture_output=True,text=True,timeout=90)
    (out/"tests.txt").write_text(tests.stdout+tests.stderr,encoding="utf-8")
    if tests.returncode:
        raise SystemExit("tests failed; no release manifest")
    primary,secondary=run(42),run(137)
    repeat=run(42)
    for report in (primary,secondary,repeat):
        if not all(r["eligible"] and len(r["rows"])==report["cases"] for r in report["results"]):
            raise SystemExit("ineligible or incomplete trusted policy; no release manifest")
    if stable(primary)!=stable(repeat):
        raise SystemExit("deterministic replay mismatch")
    xs,_=build(42)
    write_json(out/"results.json",primary)
    write_json(out/"second_public_seed.json",secondary)
    write_json(out/"example_request.json",xs[0])
    write_json(out/"example_edge_response.json",step(xs[0]))
    (out/"index.html").write_text(render(primary,xs),encoding="utf-8")
    rev=os.environ.get("GITHUB_SHA")
    if not rev:
        g=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,timeout=5)
        rev=g.stdout.strip() if g.returncode==0 else "unversioned"
    names=("tests.txt","results.json","second_public_seed.json","example_request.json","example_edge_response.json","index.html")
    hashes={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in names}
    manifest={"release":"0.2-candidate","commit":rev,"python":platform.python_version(),
       "public_cases":primary["cases"]+secondary["cases"],"policy_evaluations":sum(len(r["rows"]) for p in (primary,secondary) for r in p["results"]),
       "reproducible_P_F_A_and_rows":True,"admission":{"simulation":"PASS","hardware":"BLOCKED","open_miners":"BLOCKED","chain":"BLOCKED","physical_operation":"NOT_ADMITTED"},
       "files":hashes}
    write_json(marker,manifest)
    hashes["manifest.json"]=hashlib.sha256(marker.read_bytes()).hexdigest()
    (out/"SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n,h in hashes.items()),encoding="utf-8")
    print(json.dumps(manifest,indent=2))

if __name__=="__main__":
    main()
