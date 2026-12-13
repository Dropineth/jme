import json
import unittest
from copy import deepcopy
from collections import defaultdict
from contrib.mouchili_v02.swarmbench.scenarios_v2 import build_v2
from contrib.mouchili_v02.swarmbench.policies_v2 import eligible_v2
from swarmbench.mouchili_integration import (
    build_reviewed, prepare_request, step, checked, verify_snapshot,
    original_evidence, DOMAINS, WEIGHTS, CFG2, bridge_receiver,
)
from swarmbench.swarm_bench import fixture

class MouchiliIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xs,cls.ys=build_reviewed(42)
        cls.sample=next(x for x in cls.xs if eligible_v2(prepare_request(x)))

    def test_original_snapshot(self):
        self.assertEqual(len(verify_snapshot()),34)
        r=original_evidence()
        self.assertEqual(r["weights"],WEIGHTS)
        self.assertEqual(r["private"]["groups"]["overall"]["cases"],72)

    def test_old_index_leak_is_real(self):
        xs,ys=build_v2()
        self.assertTrue(all(int(x["scenario_id"].split("-")[-2])%2==0
                            if ys[x["scenario_id"]]["blocked"] else int(x["scenario_id"].split("-")[-2])%2==1 for x in xs))

    def test_new_opaque_ids_and_balance(self):
        self.assertEqual(len(self.xs),72)
        self.assertEqual(len({x["scenario_id"] for x in self.xs}),72)
        for x in self.xs:
            self.assertRegex(x["scenario_id"],r"^s-[0-9a-f]{24}$")
            self.assertRegex(x["agent_id"],r"^a-[0-9a-f]{24}$")
            self.assertRegex(x["frame_id"],r"^f-[0-9a-f]{24}$")
            self.assertNotIn("case_key",x)
            for m in x["peer_observations"]:
                self.assertRegex(m["event_id"],r"^e-[0-9a-f]{24}$")
        for d in DOMAINS:
            for loss in (0,30,50):
                a=[x for x in self.xs if x["agent_type"]==d and x["network_profile"]==f"loss_{loss}"]
                self.assertEqual(len(a),8)
                self.assertEqual(sum(self.ys[x["scenario_id"]]["blocked"] for x in a),4)

    def test_paired_sensor_and_truth(self):
        groups=defaultdict(list)
        for x in self.xs:
            y=self.ys[x["scenario_id"]]
            groups[y["case_key"]].append((x,y))
        self.assertEqual(len(groups),24)
        for group in groups.values():
            self.assertEqual(len(group),3)
            self.assertEqual(len({x["local_p_blocked"] for x,y in group}),1)
            self.assertEqual(len({y["blocked"] for x,y in group}),1)

    def test_repeatable(self):
        self.assertEqual(build_reviewed(42),(self.xs,self.ys))
        self.assertNotEqual(build_reviewed(137),(self.xs,self.ys))

    def test_spoof_both_origin_and_source(self):
        x=deepcopy(self.sample);m=deepcopy(x["peer_observations"][0])
        m.update(source_id="unregistered",origin_id="unregistered")
        x["peer_observations"]=[m]
        self.assertEqual(prepare_request(x)["peer_observations"],[])
        self.assertNotIn("unregistered",step(x)["decision"]["fused_state"]["source_ids"])

    def test_frame_mismatch(self):
        x=deepcopy(self.sample);m=deepcopy(x["peer_observations"][0])
        m["frame_id"]=x["frame_id"];x["peer_observations"]=[m]
        self.assertEqual(prepare_request(x)["peer_observations"],[])

    def test_duplicate_roster_fails_closed(self):
        x=deepcopy(self.sample);x["team"].append(deepcopy(x["team"][0]))
        self.assertEqual(step(x)["audio_policy"],"MUTE")
        self.assertEqual(step(x)["status"],"REJECTED")

    def test_no_usable_evidence(self):
        x=deepcopy(self.sample);x.update(local_visible=False,native_safety_alert=False,peer_observations=[])
        y=step(x)
        self.assertEqual(y["audio_policy"],"DUCK")
        self.assertEqual(y["decision"]["fused_state"]["status"],"unknown")

    def test_native_alert_and_invalid(self):
        x=deepcopy(self.sample);x["native_safety_alert"]=True
        self.assertEqual(step(x)["audio_policy"],"MUTE")
        x["local_p_blocked"]=float("nan")
        self.assertEqual(step(x)["status"],"REJECTED")
        self.assertEqual(step(x)["simulated_gain"],0.)

    def test_same_weights_and_inference_budget(self):
        self.assertEqual(CFG2["weights"],WEIGHTS)
        self.assertEqual(CFG2["limits"]["case_timeout_ms"],25)

    def test_host_bridge(self):
        rx,batches,expected,_=fixture("vehicle","blocked")
        for batch in batches:
            for data in batch: rx.ingest(data)
        x,stats=bridge_receiver(rx,{s:s.split("-peer")[0] for s in rx.keys})
        r=step(x)
        self.assertEqual(r["status"],"OK")
        self.assertEqual(len(r["decision"]["fused_state"]["source_ids"])-1,expected)
        self.assertNotIn("keys",json.dumps(r))

if __name__=="__main__": unittest.main()
