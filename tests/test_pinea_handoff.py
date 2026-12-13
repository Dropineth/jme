import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from swarmbench.swarm_bench import fixture
from swarmbench.team_smoke import cues
from swarmbench.music_bridge import make_command, canonical
from swarmbench.pinea_handoff import offline_gate, model_manifest, load_frozen, make_plan, run_case, NAMES

def rows():
    out=[]
    for kind in NAMES:
        rx,batches,_,_=fixture("vehicle",kind)
        for batch in batches:
            for raw in batch: rx.ingest(raw)
        x,_=rx.finish();now=x["timestamp_ms"];c=cues(kind,now)
        out.append({"case":kind,"input":x,"cues":c,"pass":True,
          "local_command":make_command({**x,"peer_observations":[]},c,now),
          "fused_command":make_command(x,c,now)})
    return out

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name);self.rows=rows()
        self.c=self.rows[0]["fused_command"]
    def manifest(self):
        data=b"DIAGNOSTIC TEST COMPONENT; NO MODEL"
        (self.path/"fixture.txt").write_bytes(data)
        components={"fixture.txt":hashlib.sha256(data).hexdigest()}
        m={"schema":"jme-local-engine-manifest-0.1","model_id":"test-fixture",
           "runtime":"test","identity_scope":"REFERENCE_ENGINE_ONLY","components":components,
           "model_sha256":hashlib.sha256(canonical(components)).hexdigest()}
        path=self.path/"model.json";path.write_text(json.dumps(m));return path,m
    def test_plan_uses_existing_interface(self):
        plan=make_plan(self.rows);self.assertEqual(len(plan),10)
        self.assertEqual(plan[0][1],self.c)
        self.assertEqual(plan[1][1]["audio_policy"],"DUCK")
        self.assertEqual(plan[0][1]["audio_policy"],"NORMAL")
    def test_mismatched_command(self):
        self.rows[0]["fused_command"]["fusion"]["p_blocked"]=.999
        with self.assertRaises(ValueError): make_plan(self.rows)
    def test_expired_future_and_modified(self):
        for now in (self.c["issued_at_ms"]-1,self.c["expires_at_ms"]):
            with self.assertRaises(ValueError): offline_gate(self.c,now)
        self.c["audio_policy"]="MUTE"
        with self.assertRaises(ValueError): offline_gate(self.c,self.c["issued_at_ms"])
    def test_wrong_archive(self):
        p=self.path/"wrong.zip";p.write_bytes(b"wrong")
        with self.assertRaises(ValueError): load_frozen(p)
    def test_identity_binding_and_tampering(self):
        p,m=self.manifest()
        self.assertEqual(model_manifest(p,self.path),m)
        (self.path/"fixture.txt").write_bytes(b"changed")
        with self.assertRaises(ValueError): model_manifest(p,self.path)
    def test_path_escape(self):
        p,m=self.manifest();m["components"]={"../fixture.txt":"a"*64}
        p.write_text(json.dumps(m))
        with self.assertRaises(ValueError): model_manifest(p,self.path)
    @patch("swarmbench.pinea_handoff.subprocess.run")
    def test_expiry_never_invokes_engine(self,runner):
        p,m=self.manifest()
        with self.assertRaises(ValueError):
            run_case(self.c,self.c["expires_at_ms"],"expired",self.path,"absent.py",p,self.path,m)
        runner.assert_not_called()
        self.assertFalse((self.path/"expired").exists())
    @patch("swarmbench.pinea_handoff.subprocess.run")
    def test_invalid_never_invokes_engine(self,runner):
        p,m=self.manifest();self.c["generate"]=False
        with self.assertRaises(ValueError):
            run_case(self.c,self.c["issued_at_ms"],"bad",self.path,"absent.py",p,self.path,m)
        runner.assert_not_called()
