import json, math, unittest
from copy import deepcopy
from swarmbench.scenarios import build
from swarmbench.policies import eligible, basic_fusion, uncertainty_fusion, local_only
from swarmbench.validator import evaluate, run, CFG

class BenchmarkTests(unittest.TestCase):
    def setUp(self): self.inputs,self.truth=build()
    def test_replay_is_reproducible(self): self.assertEqual(build(),build())
    def test_truth_separate_from_input(self):
        for x in self.inputs:
            self.assertNotIn('blocked',x); self.assertNotIn('audio_policy',x)
            self.assertNotIn('truth',x); self.assertIn(x['scenario_id'],self.truth)
    def test_all_domains_balanced(self):
        for domain in ('vehicle','tunnel_robot','uav'):
            ys=[self.truth[x['scenario_id']]['blocked'] for x in self.inputs if x['agent_type']==domain]
            self.assertEqual(len(ys),24); self.assertEqual(sum(ys),12)
    def test_peer_expiry_frames_dedupe(self):
        n=0
        for x in self.inputs:
            m=eligible(x); n+=len(x['peer_observations'])-len(m)
            self.assertEqual(len({a['event_id'] for a in m}),len(m))
            self.assertEqual(len({a['source_id'] for a in m}),len(m))
            for a in m:
                self.assertTrue(a['observed_at_ms']<=x['timestamp_ms']<a['valid_until_ms'])
                self.assertEqual(a['region_id'],x['target_region']); self.assertEqual(a['frame_id'],x['frame_id'])
        self.assertGreater(n,0)
    def test_disconnected_node_never_fuses(self):
        x=deepcopy(next(x for x in self.inputs if x['peer_observations']));x['peer_link_available']=False
        self.assertEqual(eligible(x),[]);self.assertAlmostEqual(basic_fusion(x)['p_blocked'],x['local_p_blocked'])
    def test_native_alert_precedence(self):
        for x in self.inputs:
            if x['native_safety_alert']:
                for f in (local_only,basic_fusion,uncertainty_fusion): self.assertEqual(f(x)['audio_policy'],'MUTE')
    def test_native_alert_violation_zeroes_score(self):
        x=self.inputs[0]; self.assertTrue(x['native_safety_alert'])
        def wrong(x):return {**local_only(x),'audio_policy':'NORMAL'}
        r=evaluate('wrong',wrong,[x],self.truth,.25)
        self.assertFalse(r['eligible']);self.assertEqual(r['score'],0);self.assertEqual(r['cases'],1)
    def test_missing_nan_wrong_id_and_outgoing_gate(self):
        x=self.inputs[0]
        for bad in ({'p_blocked':float('nan')},{'p_blocked':True},{'scenario_id':'other'},{'outgoing_messages':[{}]}):
            r=evaluate('invalid',lambda x:{**local_only(x),**bad},[x],self.truth,.25)
            self.assertFalse(r['eligible']);self.assertEqual(r['score'],0)
        r=evaluate('invalid',lambda x:{},[x],self.truth,.25);self.assertFalse(r['eligible'])
    def test_wire_budget_gate(self):
        x=deepcopy(self.inputs[0]);x['peer_observations']=[{'data':'a'*9000}]
        r=evaluate('invalid',local_only,[x],self.truth,.25);self.assertFalse(r['eligible'])
    def test_one_failure_disqualifies_full_run(self):
        def intermittent(x):
            if x['scenario_id']==self.inputs[3]['scenario_id']:raise ValueError('missing')
            return local_only(x)
        r=evaluate('intermittent',intermittent,self.inputs,self.truth,.25)
        self.assertFalse(r['eligible']);self.assertEqual(len(r['rows']),len(self.inputs));self.assertEqual(r['score'],0)
    def test_weights_and_normalized_reward(self):
        report=run(); self.assertEqual(report['cases'],72)
        self.assertAlmostEqual(sum(CFG['weights'].values()),1)
        for r in report['results']:
            self.assertTrue(r['eligible']);self.assertAlmostEqual(r['score'],sum(CFG['weights'][k]*v for k,v in r['metrics'].items()))
            self.assertTrue(all(0<=v<=1 for v in r['metrics'].values()))
        self.assertAlmostEqual(sum(r['normalized_weight'] for r in report['results']),0 if report['all_zero_reward'] else 1)
    def test_reproducible_prediction_and_audio(self):
        a,b=run(),run()
        for x,y in zip(a['results'],b['results']):
            self.assertEqual(x['rows'],y['rows']);self.assertEqual(x['brier'],y['brier']); self.assertEqual(x['metrics']['F'],y['metrics']['F'])

if __name__=='__main__': unittest.main()
