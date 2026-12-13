"""Public synthetic replay fixtures; input and truth separated at call boundary."""
from random import Random

def build(seed=42, per_domain=24):
    rng=Random(seed)
    inputs, truth = [], {}
    for domain in ('vehicle','tunnel_robot','uav'):
        for k in range(per_domain):
            blocked=(k%2==0)
            now=5000
            sid=f'{domain}-{k:03}'
            native=(k%11==0)
            connected=(k%7!=0)
            visible=(k%5==0)
            local=(rng.uniform(.72,.94) if blocked else rng.uniform(.06,.28)) if visible else rng.uniform(.36,.64)
            peers=[]
            # Independently generated observation with occasional error, plus stale,
            # misregistered, contradictory and duplicated packets.
            if connected:
                for j in range(3):
                    # Sensor class/uncertainty is chosen before sampling its error.
                    sigma=rng.choice([.25,.5,1.0,1.5])
                    accurate=rng.random() < { .25:.95,.5:.90,1.0:.80,1.5:.65}[sigma]
                    positive=blocked if accurate else not blocked
                    p=rng.uniform(.70,.94) if positive else rng.uniform(.06,.30)
                    packet={'event_id':f'{sid}-e{j}', 'source_id':f'{domain}-peer{j}', 'event_type':'region_obstruction',
                            'frame_id':'shared-local', 'region_id':'ahead', 'observed_at_ms':now-100-j*80,
                            'valid_until_ms':now+900, 'p_blocked':round(p,4), 'position_m':[8.0,0.0,0.0],
                            'position_sigma_m':sigma}
                    if (k+j)%9==0: packet.update(observed_at_ms=now-2000,valid_until_ms=now-10)
                    if (k+j)%13==0: packet['frame_id']='unregistered-frame'
                    peers.append(packet)
                if k%4==0: peers.append(dict(peers[0]))
                if k%6==0:
                    peers.append({**peers[-1], 'event_id':f'{sid}-wrong-region','region_id':'opposite'})
            x={'schema_version':'0.1.0','scenario_id':sid,'agent_id':f'{domain}-ego','agent_type':domain,
               'timestamp_ms':now,'frame_id':'shared-local','pose_m':[0.0,0.0,0.0], 'pose_sigma_m':.2,
               'target_region':'ahead','local_p_blocked':round(local,4),'local_visible':visible,
               'peer_link_available':connected,'native_safety_alert':native,'peer_observations':peers}
            # Independent scenario oracle: simulated obstruction and native alert.
            # A loss of both peer and local observation is UNKNOWN; duck in this test.
            audio='MUTE' if native else ('DUCK' if blocked or (not connected and not visible) else 'NORMAL')
            inputs.append(x); truth[sid]={'blocked':int(blocked),'audio_policy':audio}
    return inputs,truth
