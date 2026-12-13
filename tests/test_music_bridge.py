import copy
import unittest
from swarmbench.swarm_bench import fixture
from swarmbench.team_smoke import cues
from swarmbench.music_bridge import make_command, mock_receipt, verify_receipt, validate_command, sha256

def state(kind="clear"):
    rx,batches,_,_=fixture("vehicle",kind)
    for batch in batches:
        for raw in batch: rx.ingest(raw)
    return rx.finish()[0]

class MusicBridgeTests(unittest.TestCase):
    def setUp(self):
        self.x=state()
        self.now=self.x["timestamp_ms"]
        self.c=cues("clear",self.now)
    def command(self): return make_command(self.x,self.c,self.now)
    def resign(self,c): return {**c,"command_id":sha256({k:v for k,v in c.items() if k!="command_id"})}
    def test_existing_model_contract_not_generator(self):
        c=self.command()
        r=mock_receipt(c)
        self.assertEqual(c["schema"],"jme-music-command-0.1")
        self.assertEqual(r["rendered_pcm_frames"],0)
        self.assertEqual(verify_receipt(c,r,self.now)["engine_evidence"],"MOCK_ONLY")
    def test_clear_collaboration(self):
        local=make_command({**self.x,"peer_observations":[]},self.c,self.now)
        fused=self.command()
        self.assertGreater(local["fusion"]["p_blocked"],fused["fusion"]["p_blocked"])
        self.assertEqual((local["audio_policy"],fused["audio_policy"]),("DUCK","NORMAL"))
    def test_water_is_proxy(self):
        self.assertEqual(self.command()["cues"]["weather"]["basis"],"WATER_PROXY")
        self.c["weather"]["value"]="clear"
        with self.assertRaises(ValueError): self.command()
    def test_motion_not_car_speed(self):
        self.c["speed_mps"]={"value":4.,"basis":"IMU_PROXY"}
        with self.assertRaises(ValueError): self.command()
    def test_synthetic_not_telemetry(self):
        self.c["speed_mps"]={"value":5.,"basis":"VEHICLE_TELEMETRY_REPORTED"}
        with self.assertRaises(ValueError): self.command()
    def test_native_alert(self):
        x=state("native_alert")
        c=make_command(x,cues("native_alert",x["timestamp_ms"]),x["timestamp_ms"])
        self.assertFalse(c["generate"])
        self.assertEqual(c["audio_policy"],"MUTE")
    def test_driver_load_demo_only(self):
        self.c["driver_load"]={"value":"high","basis":"SIMULATED"}
        c=self.command()
        self.assertEqual(c["fusion"]["validator_audio_policy"],"NORMAL")
        self.assertEqual(c["audio_policy"],"DUCK")
    def test_driver_diagnosis_rejected(self):
        self.c["driver_load"]={"value":"high","basis":"CAMERA_DIAGNOSIS"}
        with self.assertRaises(ValueError): self.command()
    def test_stale_and_future(self):
        for t in (self.now-1,self.now+1000):
            with self.assertRaises(ValueError): make_command(self.x,self.c,t)
    def test_expired_receipt(self):
        c=self.command()
        with self.assertRaises(ValueError): verify_receipt(c,mock_receipt(c),c["expires_at_ms"])
    def test_wrong_command_binding(self):
        c=self.command();r={**mock_receipt(c),"command_id":"0"*64}
        with self.assertRaises(ValueError): verify_receipt(c,r,self.now)
    def test_wrong_policy(self):
        c=self.command();r={**mock_receipt(c),"applied_policy":"MUTE"}
        with self.assertRaises(ValueError): verify_receipt(c,r,self.now)
    def test_command_tamper(self):
        c=self.command();c["fusion"]["p_blocked"]=.99
        with self.assertRaises(ValueError): validate_command(c)
    def test_rehashed_cannot_weaken_policy(self):
        x=state("native_alert")
        c=make_command(x,cues("native_alert",x["timestamp_ms"]),x["timestamp_ms"])
        c.update(audio_policy="NORMAL",generate=True)
        with self.assertRaises(ValueError): validate_command(self.resign(c))
    def test_mock_cannot_claim_audio(self):
        c=self.command();r={**mock_receipt(c),"rendered_pcm_frames":128,"pcm_sha256":"a"*64}
        with self.assertRaises(ValueError): verify_receipt(c,r,self.now)
    def test_model_report_not_hardware_proof(self):
        c=self.command()
        r={**mock_receipt(c),"engine_mode":"ENGINE_REPORTED","model_id":"adapter-demo",
           "model_sha256":"a"*64,"rendered_pcm_frames":256,"pcm_sha256":"b"*64}
        v=verify_receipt(c,r,self.now)
        self.assertEqual(v["engine_evidence"],"SELF_REPORTED_NOT_INDEPENDENTLY_VERIFIED")
        self.assertEqual(v["hardware_admission"],"BLOCKED")
    def test_model_missing_pcm(self):
        c=self.command();r={**mock_receipt(c),"engine_mode":"ENGINE_REPORTED","model_sha256":"a"*64}
        with self.assertRaises(ValueError): verify_receipt(c,r,self.now)
    def test_missing_peers_conservative(self):
        x=state("link_down");c=make_command(x,cues("link_down",x["timestamp_ms"]),x["timestamp_ms"])
        self.assertEqual(c["audio_policy"],"DUCK")
