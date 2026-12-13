import copy
import json
import tempfile
import unittest
from pathlib import Path
from swarmbench.gates import DOMAINS
from swarmbench.swarm_bench import fixture, KINDS, run_case
from swarmbench.swarm_link import canonical, decode
from swarmbench.weight_intent import allocation, prepare
from swarmbench.v2 import run as replay
from swarmbench.pilot_journal import Journal
from swarmbench.lab_cli import prepare as prepare_lab, receiver_config, host, read

class LinkTests(unittest.TestCase):
    def test_all_fixture_gates_in_both_orders(self):
        for domain in DOMAINS:
            for kind in KINDS:
                for reverse in (False,True):
                    with self.subTest(domain=domain,kind=kind,reverse=reverse):
                        rx,batches,expected,reason=fixture(domain,kind)
                        wires=[d for batch in batches for d in batch]
                        for raw in reversed(wires) if reverse else wires:
                            rx.ingest(raw)
                        x,stats=rx.finish()
                        self.assertEqual(stats["accepted_observations"],expected)
                        if reason: self.assertGreater(stats["ingress_reasons"].get(reason,0),0)
                        if kind=="wire_overflow": self.assertTrue(stats["budget_failed"])
    def test_relative_frame(self):
        rx,batches,_,_=fixture("vehicle","blocked")
        for b in batches:
            for raw in b: rx.ingest(raw)
        x,_=rx.finish()
        for m in x["peer_observations"]:
            self.assertEqual(m["frame_id"],"ego-local")
            for actual,expected in zip(m["position_m"],(8,0,0)):
                self.assertAlmostEqual(actual,expected)
            self.assertGreater(m["position_sigma_m"],.3)
    def test_malformed_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'x'*1201,b'\xff'):
            with self.assertRaises(ValueError): decode(raw)
    def test_context_binding(self):
        rx,batches,_,_=fixture("vehicle","blocked")
        other,_,_,_=fixture("vehicle","blocked")
        other.keys=rx.keys
        self.assertEqual(other.ingest(batches[0][0]),"context")
    def test_tampered_signature(self):
        rx,batches,_,_=fixture("uav","blocked")
        env=decode(batches[0][0]);env["sequence"]=3
        self.assertEqual(rx.ingest(canonical(env)),"authentication")
    def test_process_udp(self):
        r=run_case("tunnel_robot","native_alert")
        self.assertEqual((r["sender_processes"],r["received_datagrams"],r["accepted_observations"],r["audio_policy"]),(2,2,2,"MUTE"))
    def test_lab_config(self):
        with tempfile.TemporaryDirectory() as d:
            out=prepare_lab(Path(d)/"lab","uav")
            rx,n=receiver_config(out/"receiver.json")
            self.assertEqual(n,2)
            self.assertEqual(rx.request["agent_type"],"uav")
            self.assertEqual(len(read(out/"sender-0.json")["datagrams"]),1)
            self.assertNotIn("keys_hex",read(out/"sender-0.json"))
    def test_lab_addresses(self):
        for s in ("127.0.0.1","10.1.2.3","192.168.5.2"): self.assertEqual(host(s),s)
        for s in ("0.0.0.0","8.8.8.8","224.0.0.1","::1","192.168.255.255"):
            with self.assertRaises(ValueError): host(s)

class WeightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=replay(42,4)
    def test_recompute(self):
        r=prepare(self.report,"a"*40)
        self.assertFalse(r["submit"])
        self.assertIsNone(r["netuid"])
        self.assertEqual(r["chain_admission"],"BLOCKED")
        if r["weights"]: self.assertAlmostEqual(sum(r["weights"]),1)
    def test_score_tamper(self):
        r=copy.deepcopy(self.report);r["results"][0]["score"]=.999
        with self.assertRaises(ValueError): prepare(r,"a"*40)
    def test_row_tamper(self):
        r=copy.deepcopy(self.report);r["results"][0]["rows"][0]["truth"]=1-r["results"][0]["rows"][0]["truth"]
        with self.assertRaises(ValueError): prepare(r,"a"*40)
    def test_missing_case(self):
        r=copy.deepcopy(self.report);r["results"][0]["rows"].pop()
        with self.assertRaises(ValueError): prepare(r,"a"*40)
    def test_missing_reference_and_zero(self):
        for scores in ({"ref":None,"a":.9},{"ref":.9,"a":.9}):
            r=allocation(scores,"ref",{"ref":1,"a":2})
            self.assertEqual(r["weights"],[]);self.assertFalse(r["submit"])
    def test_duplicate_uids(self):
        with self.assertRaises(ValueError): allocation({"ref":.5,"a":.6},"ref",{"ref":2,"a":2})

class JournalTests(unittest.TestCase):
    def row(self,domain):
        return {"scope":"synthetic_host_loopback","case_id":domain+"-case","domain":domain,"fault":"blocked",
                "sent_datagrams":2,"received_datagrams":2,"received_bytes":1000,"transport_missing":0,
                "intentionally_withheld":0,"expected_accepted":2,"accepted_observations":2,
                "host_round_ms":10.,"audio_policy":"DUCK","native_alert":False,"pass":True}
    def test_durable_replay_and_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"journal.sqlite"
            with Journal(path) as j:
                for domain in DOMAINS:
                    self.assertEqual(j.append("run-1",self.row(domain)),"APPENDED")
                    self.assertEqual(j.append("run-1",self.row(domain)),"IDEMPOTENT")
                with self.assertRaises(ValueError): j.append("run-1",{**self.row("vehicle"),"host_round_ms":11})
                before=j.summary("run-1");j.checkpoint()
            with Journal(path) as j: self.assertEqual(j.summary("run-1"),before)
    def test_corrupt_payload(self):
        with tempfile.TemporaryDirectory() as d:
            with Journal(Path(d)/"journal.sqlite") as j:
                j.append("run-1",self.row("vehicle"))
                j.db.execute("UPDATE evidence SET digest=?",("x"*64,))
                with self.assertRaises(ValueError): j.summary("run-1")
    def test_false_pass(self):
        with tempfile.TemporaryDirectory() as d:
            with Journal(Path(d)/"journal.sqlite") as j:
                with self.assertRaises(ValueError):
                    j.append("run-1",{**self.row("vehicle"),"accepted_observations":1})
    def test_scope_not_promoted(self):
        with tempfile.TemporaryDirectory() as d:
            with Journal(Path(d)/"journal.sqlite") as j:
                with self.assertRaises(ValueError):
                    j.append("run-1",{**self.row("vehicle"),"scope":"real_hardware"})
