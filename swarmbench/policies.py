"""Trusted reference implementations. No I/O, no control of physical devices."""
from math import exp,log

def audio(x,p):
    if x['native_safety_alert']: return 'MUTE'
    if not x['peer_link_available'] and not x['local_visible']: return 'DUCK'
    return 'DUCK' if p>=.55 else 'NORMAL'

def output(x,p):
    return {'scenario_id':x['scenario_id'],'p_blocked':round(p,8),
            'uncertainty':round(1-abs(2*p-1),8),'audio_policy':audio(x,p),'outgoing_messages':[]}

def eligible(x):
    seen=set(); sources=set(); result=[]
    if not x['peer_link_available']: return result
    for m in x['peer_observations']:
        if m['event_id'] in seen or m['source_id'] in sources: continue
        if m['frame_id']!=x['frame_id'] or m['region_id']!=x['target_region']: continue
        if not m['observed_at_ms']<=x['timestamp_ms']<m['valid_until_ms']: continue
        seen.add(m['event_id']); sources.add(m['source_id']); result.append(m)
    return result

def local_only(x): return output(x,x['local_p_blocked'])

def basic_fusion(x):
    p=[x['local_p_blocked']]+[m['p_blocked'] for m in eligible(x)]
    return output(x,sum(p)/len(p))

def uncertainty_fusion(x):
    # Fixed demonstrator heuristic, not a trained or safety-certified model.
    def logit(p):
        p=min(.99,max(.01,p));return log(p/(1-p))
    z=logit(x['local_p_blocked'])*(1 if x['local_visible'] else .45)
    for m in eligible(x):
        age=x['timestamp_ms']-m['observed_at_ms']
        w=exp(-age/2000)/(1+m['position_sigma_m']**2)
        z+=w*logit(m['p_blocked'])
    return output(x,1/(1+exp(-max(-12,min(12,z)))))

POLICIES={'local_only':local_only,'basic_fusion':basic_fusion,'uncertainty_fusion':uncertainty_fusion}
