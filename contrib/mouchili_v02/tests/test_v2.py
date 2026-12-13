import json
import math
import sys
import unittest
from copy import deepcopy
from math import sqrt

from swarmbench.isolation_v2 import run_json_subprocess, run_reference_isolated
from swarmbench.policies_v2 import (basic_fusion_v2, eligible_v2, local_only_v2,
                                    uncertainty_fusion_v2)
from swarmbench.scenarios_v2 import build_v2
from swarmbench.schema_v2 import validate_output, validate_request
from swarmbench.validator_v2 import (CFG2, assign_rewards, evaluate_core,
                                     evaluate_split, run_v2)


class SwarmBenchV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs, cls.truth = build_v2(per_domain=4)

    def test_01_replay_reproducible(self):
        self.assertEqual(build_v2(per_domain=4), (self.inputs, self.truth))

    def test_02_truth_and_seed_outside_request(self):
        for request in self.inputs:
            self.assertNotIn("blocked", request)
            self.assertNotIn("audio_policy", request)
            self.assertNotIn("seed", request)
            self.assertIn(request["scenario_id"], self.truth)

    def test_03_four_agent_heterogeneous_ground_air_teams(self):
        for request in self.inputs:
            team = request["team"]
            self.assertEqual(len(team), 4)
            types = {member["agent_type"] for member in team}
            self.assertIn("uav", types)
            self.assertTrue(types & {"vehicle", "tunnel_robot"})
            self.assertGreaterEqual(len(types), 3)

    def test_04_domain_loss_and_label_balance(self):
        for domain in ("vehicle", "tunnel_robot", "uav"):
            for loss in (0, 30, 50):
                cases = [x for x in self.inputs if x["agent_type"] == domain and x["network_profile"] == f"loss_{loss}"]
                self.assertEqual(len(cases), 4)
                self.assertEqual(sum(self.truth[x["scenario_id"]]["blocked"] for x in cases), 2)

    def test_05_strict_request_validation(self):
        request = deepcopy(self.inputs[0])
        validate_request(request)
        for key, value in (("unknown", 1), ("local_p_blocked", float("nan")),
                           ("local_visible", 1), ("pose_m", [0, 0])):
            bad = deepcopy(request)
            bad[key] = value
            with self.assertRaises(ValueError):
                validate_request(bad)
        bad = deepcopy(request)
        del bad["team"]
        with self.assertRaises(ValueError):
            validate_request(bad)

    def test_06_strict_output_validation(self):
        request = self.inputs[0]
        output = local_only_v2(request)
        validate_output(output, request)
        for key, value in (("scenario_id", "wrong"), ("p_blocked", True),
                           ("audio_policy", "LOUD"), ("extra", 1)):
            bad = dict(output)
            bad[key] = value
            with self.assertRaises(ValueError):
                validate_output(bad, request)
        bad = dict(output)
        bad["outgoing_messages"] = [{"event_id": "incomplete"}]
        with self.assertRaises(ValueError):
            validate_output(bad, request)

    def test_07_adversarial_generated_events_never_get_credit(self):
        markers = ("stale", "wrong-region", "future")
        seen = set()
        for request in build_v2(per_domain=12)[0]:
            eligible = eligible_v2(request)
            ids = {m["event_id"] for m in eligible}
            self.assertEqual(len(ids), len(eligible))
            self.assertEqual(len({m["source_id"] for m in eligible}), len(eligible))
            for message in request["peer_observations"]:
                if any(marker in message["event_id"] for marker in markers):
                    seen.add(message["event_id"].split("-")[-1])
                    self.assertNotIn(message["event_id"], ids)
            for event_id in {m["event_id"] for m in request["peer_observations"]}:
                copies = [m for m in request["peer_observations"] if m["event_id"] == event_id]
                if len({m["p_blocked"] for m in copies}) > 1:
                    self.assertNotIn(event_id, ids)
        self.assertTrue({"stale", "region", "future"} <= seen)

    def test_08_disconnected_node_never_fuses(self):
        request = deepcopy(next(x for x in self.inputs if x["peer_observations"]))
        request["peer_link_available"] = False
        self.assertEqual(eligible_v2(request), [])
        self.assertEqual(basic_fusion_v2(request)["p_blocked"], request["local_p_blocked"])

    def test_09_frame_transform_and_uncertainty(self):
        checked = 0
        for request in self.inputs:
            for message in eligible_v2(request):
                distance = sqrt(sum((message["position_m"][i] - request["target_position_m"][i]) ** 2 for i in range(3)))
                self.assertLessEqual(distance, 1 + message["position_sigma_total"])
                self.assertGreaterEqual(message["position_sigma_total"], message["position_sigma_m"])
                checked += 1
        self.assertGreater(checked, 0)

    def test_10_origin_spoof_rejected(self):
        request = deepcopy(next(x for x in self.inputs if eligible_v2(x)))
        source = eligible_v2(request)[0]["source_id"]
        for message in request["peer_observations"]:
            if message["source_id"] == source:
                message["origin_id"] = "spoofed-origin"
        self.assertNotIn(source, {m["source_id"] for m in eligible_v2(request)})

    def test_11_wrong_transform_rejected(self):
        request = deepcopy(next(x for x in self.inputs if eligible_v2(x)))
        source = eligible_v2(request)[0]["source_id"]
        frame = next(m["frame_id"] for m in request["peer_observations"] if m["source_id"] == source)
        for transform in request["frame_transforms"]:
            if transform["source_frame"] == frame:
                transform["translation_m"][0] += 1000
        self.assertNotIn(source, {m["source_id"] for m in eligible_v2(request)})

    def test_12_contradictory_event_rejected_not_first_wins(self):
        request = deepcopy(next(x for x in self.inputs if eligible_v2(x)))
        message = deepcopy(eligible_v2(request)[0])
        message.pop("position_sigma_total")
        conflict = deepcopy(message)
        conflict["p_blocked"] = 1 - message["p_blocked"]
        request["peer_observations"] = [message, conflict]
        self.assertEqual(eligible_v2(request), [])

    def test_13_network_profile_does_not_change_truth_or_sensor(self):
        grouped = {}
        for request in self.inputs:
            truth = self.truth[request["scenario_id"]]
            grouped.setdefault(truth["case_key"], []).append((request, truth))
        for cases in grouped.values():
            self.assertEqual(len(cases), 3)
            self.assertEqual(len({case[1]["blocked"] for case in cases}), 1)
            self.assertEqual(len({case[0]["local_p_blocked"] for case in cases}), 1)

    def test_14_native_alert_priority(self):
        for request in self.inputs:
            if request["native_safety_alert"]:
                for policy in (local_only_v2, basic_fusion_v2, uncertainty_fusion_v2):
                    self.assertEqual(policy(request)["audio_policy"], "MUTE")

    def test_15_native_alert_violation_zeroes_score(self):
        request = next(x for x in self.inputs if x["native_safety_alert"])
        def wrong(value):
            return {**local_only_v2(value), "audio_policy": "NORMAL"}
        result = evaluate_core("wrong", wrong, [request], self.truth, .25)
        self.assertFalse(result["eligible"])
        self.assertEqual(result["score"], 0)

    def test_16_wire_budget_gate(self):
        request = deepcopy(next(x for x in self.inputs if x["peer_observations"]))
        request["peer_observations"] = [deepcopy(request["peer_observations"][0]) for _ in range(40)]
        result = evaluate_core("basic_fusion", basic_fusion_v2, [request], self.truth, .25)
        self.assertFalse(result["eligible"])
        self.assertTrue(any("wire budget" in error["reason"] for error in result["errors"]))

    def test_17_reproducible_p_f_a_and_group_metrics(self):
        first = evaluate_split(self.inputs, self.truth)
        second = evaluate_split(self.inputs, self.truth)
        self.assertEqual(set(first), {"overall", "domain_vehicle", "domain_tunnel_robot", "domain_uav", "loss_0", "loss_30", "loss_50"})
        for group in first:
            self.assertEqual(first[group]["cases"], 36 if group == "overall" else 12)
            for left, right in zip(first[group]["results"], second[group]["results"]):
                for metric in ("P", "F", "A"):
                    self.assertEqual(left["metrics"][metric], right["metrics"][metric])
                self.assertEqual(sum(CFG2["weights"].values()), 1)

    def test_18_all_zero_reward_branch(self):
        results = [{"name": "basic_fusion", "eligible": True, "score": .5},
                   {"name": "other", "eligible": True, "score": .4}]
        self.assertTrue(assign_rewards(results))
        self.assertEqual(sum(result["normalized_weight"] for result in results), 0)

    def test_19_private_summary_has_no_secret_or_case_rows(self):
        secret = 918273645
        report = run_v2(per_domain=1, private_seed=secret)
        private = json.dumps(report["private"])
        self.assertNotIn(str(secret), private)
        self.assertNotIn('"rows"', private)
        self.assertNotIn('"scenario_id"', private)
        self.assertNotIn('"blocked"', private)
        self.assertIn("seed_sha256", report["private"])

    def test_20_isolated_reference_matches_direct(self):
        request = next(x for x in self.inputs if x["peer_observations"])
        result = run_reference_isolated("basic_fusion", request)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["output"], basic_fusion_v2(request))

    def test_21_subprocess_hard_wall_timeout(self):
        result = run_json_subprocess([sys.executable, "-c", "import time; time.sleep(2)"], {}, timeout_ms=50)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "hard_wall_timeout")

    def test_22_unapproved_policy_rejected(self):
        result = run_reference_isolated("arbitrary_module", self.inputs[0])
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "unapproved_reference_policy")


if __name__ == "__main__":
    unittest.main()
