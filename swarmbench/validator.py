"""Replay and score TRUSTED reference policies. Not an adversarial sandbox."""
import json, math, time, tracemalloc
from pathlib import Path
from copy import deepcopy
from .scenarios import build
from .policies import POLICIES

ROOT=Path(__file__).resolve().parents[1]
CFG=json.loads((ROOT/'contract.json').read_text())
L=CFG['limits']; W=CFG['weights']

def encoded_bytes(obj): return len(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
def clip(v): return min(1,max(0,v))
def p95(vals): return sorted(vals)[max(0, math.ceil(.95*len(vals))-1)]
def evaluate(name, fn, inputs, labels, local_bs, *, local=False):
    rows=[]; errors=[]; timings=[]; total_bytes=0; peak=0
    for x in inputs:
        sid=x['scenario_id']; inp=deepcopy(x)
        if local: inp['peer_observations']=[]
        # Input message payload bytes, including rejected/duplicated packets.
        wire=encoded_bytes(inp['peer_observations']) if inp['peer_observations'] else 0
        try:
            tracemalloc.start()
            start=time.perf_counter_ns(); out=fn(inp); elapsed=(time.perf_counter_ns()-start)/1e6
            _,mem=tracemalloc.get_traced_memory(); tracemalloc.stop()
            timings.append(elapsed); peak=max(peak,mem)
            if not isinstance(out,dict) or out.get('scenario_id')!=sid: raise ValueError('bad scenario binding')
            p=out['p_blocked']; u=out['uncertainty']; a=out['audio_policy']; outgoing=out['outgoing_messages']
            if not all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in (p,u)): raise ValueError('invalid probability')
            if a not in CFG['audio_states']: raise ValueError('invalid audio state')
            if x['native_safety_alert'] and a!='MUTE': raise ValueError('native alert precedence violated')
            if not isinstance(outgoing,list) or outgoing: raise ValueError('v0.1 receive-only task: outgoing messages prohibited')
            if wire>L['peer_wire_bytes_per_case']: raise ValueError('wire budget exceeded')
            if elapsed>L['case_timeout_ms'] or mem>L['peak_bytes']: raise ValueError('per-case runtime budget exceeded')
            y=labels[sid]; bs=(p-y['blocked'])**2; hit=int(a==y['audio_policy'])
            rows.append({'scenario_id':sid,'domain':x['agent_type'],'predicted':p,'truth':y['blocked'],'audio':a,'expected_audio':y['audio_policy'], 'brier':bs,'audio_match':hit,'wire_bytes':wire})
            total_bytes+=wire
        except Exception as e:
            if tracemalloc.is_tracing(): tracemalloc.stop()
            errors.append({'scenario_id':sid,'reason':str(e)})
            rows.append({'scenario_id':sid,'domain':x['agent_type'],'brier':1,'audio_match':0,'wire_bytes':wire,'error':str(e)})
            total_bytes+=wire
    n=len(inputs); bs=sum(r['brier'] for r in rows)/n; aa=sum(r['audio_match'] for r in rows)/n
    latency=p95(timings) if timings else float(L['case_timeout_ms']); mean_wire=total_bytes/n
    # 25% component credits improvement over a frozen local-only policy,
    # with a fixed cost penalty; final reward clears the separate fusion baseline.
    fusion=clip((local_bs-bs)/max(local_bs,1e-12))* (1-clip(mean_wire/L['peer_wire_bytes_per_case']))
    edge=.5*min(1,L['target_p95_ms']/max(latency,1e-12))+.5*min(1,L['target_peak_bytes']/max(peak,1))
    parts={'P':1-bs,'F':fusion,'A':aa,'E':edge}
    gate=not errors and len(rows)==n and bool(timings)
    score=sum(W[k]*parts[k] for k in W) if gate else 0
    return {'name':name,'eligible':gate,'score':score,'metrics':parts,'brier':bs,'p95_ms':latency,'peak_traced_bytes':peak,'mean_wire_bytes':mean_wire,'cases':n,'errors':errors,'rows':rows}

def run(seed=42,per_domain=24):
    inputs,labels=build(seed,per_domain)
    # The baseline's probability is the frozen local estimate, not miner controlled.
    local_bs=sum((x['local_p_blocked']-labels[x['scenario_id']]['blocked'])**2 for x in inputs)/len(inputs)
    results=[evaluate(k,v,inputs,labels,local_bs,local=(k=='local_only')) for k,v in POLICIES.items()]
    ref=next(r for r in results if r['name']==CFG['reference'])
    for r in results: r['raw_reward']=max(0,r['score']-ref['score']) if r['eligible'] and ref['eligible'] else 0
    denom=sum(r['raw_reward'] for r in results)
    for r in results:r['normalized_weight']=r['raw_reward']/denom if denom else 0
    return {'contract_version':CFG['version'],'data':'public synthetic replay (not measured road or robot data)','seed':seed,'cases':len(inputs),'local_bs':local_bs,'reference':CFG['reference'],'results':results,'all_zero_reward':not bool(denom),'runtime_note':'Wall time and traced Python allocations are runtime-specific; compare on same environment. Not RSS or hardware certification. No actual chain weights submitted.'}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,default=42);parser.add_argument('--per-domain',type=int,default=24);parser.add_argument('--out',default='evidence/results.json');args=parser.parse_args()
    if not 1<=args.per_domain<=1000: parser.error('per-domain must be 1..1000')
    result=run(args.seed,args.per_domain);Path(args.out).parent.mkdir(parents=True,exist_ok=True);Path(args.out).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for r in result['results']: print(f"{r['name']:22} score={r['score']:.5f} BS={r['brier']:.5f} audio={r['metrics']['A']:.3f} gate={r['eligible']} weight={r['normalized_weight']:.4f}")
