import unittest
from copy import deepcopy
from swarmbench.gates import validate_request,sanitize_peers,validate_response
from swarmbench.v2 import build,guarded,rewards,run
from swarmbench.policies import basic_fusion
from swarmbench.edge import step

class V2Tests(unittest.TestCase):
    def setUp(self):
        self.xs,self.ys=build()
        self.x=deepcopy(next(x for x in self.xs if sanitize_peers(x)))
        self.m=deepcopy(sanitize_peers(self.x)[0])
        self.x["peer_observations"]=[self.m]

    def test_opaque_balanced_replay(self):
        self.assertEqual(build(),build())
        self.assertEqual(len({x["scenario_id"] for x in self.xs}),72)
        for domain in ("vehicle","tunnel_robot","uav"):
            xs=[x for x in self.xs if x["agent_type"]==domain]
            self.assertEqual(sum(self.ys[x["scenario_id"]]["blocked"] for x in xs),12)
        self.assertTrue(all(x["scenario_id"].startswith("s-") and "truth" not in x for x in self.xs))
        self.assertNotEqual(build(42),build(43))

    def test_all_requests_valid(self):
        for x in self.xs:
            self.assertEqual(validate_request(x),x)

    def test_strict_top_level(self):
        for change in ({"truth":1},{"timestamp_ms":True},{"local_p_blocked":float("nan")},
                       {"local_visible":1},{"pose_m":[0,0]},{"schema_version":"2"}):
            with self.assertRaises(ValueError):
                validate_request({**self.x,**change})

    def test_strict_packet(self):
        for change in ({"p_blocked":True},{"position_sigma_m":-1},{"event_type":"unknown"},
                       {"valid_until_ms":0},{"extra":"truth"}):
            with self.assertRaises(ValueError):
                validate_request({**self.x,"peer_observations":[{**self.m,**change}]})

    def test_duplicate_same_payload_once(self):
        self.x["peer_observations"]=[self.m,deepcopy(self.m)]
        self.assertEqual(sanitize_peers(self.x),[self.m])

    def test_conflicting_event_rejected_order_independent(self):
        other={**self.m,"p_blocked":1-self.m["p_blocked"]}
        for packets in ([self.m,other],[other,self.m]):
            self.x["peer_observations"]=packets
            self.assertEqual(sanitize_peers(self.x),[])

    def test_same_source_multiple_events_rejected(self):
        self.x["peer_observations"]=[self.m,{**self.m,"event_id":"new-event"}]
        self.assertEqual(sanitize_peers(self.x),[])

    def test_stale_future_wrong_frame_wrong_region_self(self):
        now=self.x["timestamp_ms"]
        for c in ({"observed_at_ms":now-1,"valid_until_ms":now},{"observed_at_ms":now+1,"valid_until_ms":now+2},
                  {"frame_id":"other"},{"region_id":"other"},{"source_id":self.x["agent_id"]}):
            self.x["peer_observations"]=[{**self.m,**c}]
            self.assertEqual(sanitize_peers(self.x),[])

    def test_disconnect_unknown_ducks(self):
        self.x.update(peer_link_available=False,local_visible=False,native_safety_alert=False)
        self.assertEqual(sanitize_peers(self.x),[])
        self.assertEqual(step(self.x)["decision"]["audio_policy"],"DUCK")

    def test_native_alert_always_mute(self):
        self.x["native_safety_alert"]=True
        r=step(self.x)
        self.assertEqual(r["simulated_gain"],0.)
        self.assertEqual(r["decision"]["audio_policy"],"MUTE")

    def test_invalid_edge_state_fail_closed(self):
        r=step({**self.x,"local_p_blocked":float("inf")})
        self.assertEqual((r["status"],r["decision"],r["simulated_gain"]),("REJECTED",None,0.))

    def test_response_strict(self):
        y=guarded(basic_fusion)(self.x)
        for c in ({"truth":1},{"scenario_id":"wrong"},{"p_blocked":True},{"outgoing_messages":[{}]}):
            with self.assertRaises(ValueError):
                validate_response(self.x,{**y,**c})

    def test_all_zero_no_fallback_payment(self):
        r=[{"name":"base","eligible":True,"score":.8},{"name":"x","eligible":True,"score":.7}]
        self.assertTrue(rewards(r,"base"))
        self.assertEqual(sum(x["normalized_weight"] for x in r),0.)

    def test_ineligible_reference_no_payment(self):
        r=[{"name":"base","eligible":False,"score":0.},{"name":"x","eligible":True,"score":.9}]
        self.assertTrue(rewards(r,"base"))
        self.assertEqual(r[1]["normalized_weight"],0.)

    def test_public_suite_complete(self):
        report=run(42)
        self.assertEqual(report["cases"],72)
        for r in report["results"]:
            self.assertTrue(r["eligible"],r["errors"])
            self.assertEqual(len(r["rows"]),72)
            self.assertEqual(sum(d["cases"] for d in r["domains"].values()),72)
        self.assertAlmostEqual(sum(r["normalized_weight"] for r in report["results"]),0. if report["all_zero_reward"] else 1.)

if __name__=="__main__":
    unittest.main()
