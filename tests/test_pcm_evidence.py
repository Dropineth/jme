import hashlib
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from swarmbench.swarm_bench import fixture
from swarmbench.team_smoke import cues
from swarmbench.music_bridge import make_command, mock_receipt
from swarmbench.pcm_evidence import verify_capture, inspect_pcm

MODEL="a"*64

class PcmEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"capture.wav"
    def command(self,kind):
        rx,batches,_,_=fixture("vehicle",kind)
        for batch in batches:
            for raw in batch: rx.ingest(raw)
        x,_=rx.finish()
        return make_command(x,cues(kind,x["timestamp_ms"]),x["timestamp_ms"])
    def capture(self,values):
        raw=struct.pack("<"+"h"*len(values),*values)
        with wave.open(str(self.path),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(raw)
        return raw
    def receipt(self,c,raw):
        return {**mock_receipt(c),"engine_mode":"ENGINE_REPORTED","model_id":"synthetic-adapter-test",
                "model_sha256":MODEL,"rendered_pcm_frames":len(raw)//2 if c["generate"] else 0,
                "pcm_sha256":hashlib.sha256(raw).hexdigest() if c["generate"] else None}
    def verify(self,c,r):
        return verify_capture(c,r,self.path,c["issued_at_ms"],MODEL)
    def test_nonzero_pcm_file(self):
        c=self.command("clear");raw=self.capture([0,1,-2,0]*40);r=self.receipt(c,raw)
        v=self.verify(c,r);self.assertEqual(v["status"],"PCM_FILE_CONSISTENT")
        self.assertEqual(v["capture"]["nonzero_samples"],80)
        self.assertFalse(v["live_model_execution_verified"])
    def test_mute_silent_file(self):
        c=self.command("native_alert");raw=self.capture([0]*160);r=self.receipt(c,raw)
        v=self.verify(c,r);self.assertEqual(v["capture"]["nonzero_samples"],0)
        self.assertFalse(v["physical_mute_verified"])
    def test_mute_leak_rejected(self):
        c=self.command("native_alert");raw=self.capture([0,1]*80)
        with self.assertRaises(ValueError): self.verify(c,self.receipt(c,raw))
    def test_mock_rejected(self):
        c=self.command("clear");self.capture([1]*160)
        with self.assertRaises(ValueError): self.verify(c,mock_receipt(c))
    def test_digest_mismatch(self):
        c=self.command("clear");raw=self.capture([1]*160);r=self.receipt(c,raw)
        with self.assertRaises(ValueError): self.verify(c,{**r,"pcm_sha256":"b"*64})
    def test_model_mismatch(self):
        c=self.command("clear");raw=self.capture([1]*160);r=self.receipt(c,raw)
        with self.assertRaises(ValueError): self.verify(c,{**r,"model_sha256":"b"*64})
    def test_silent_generating_rejected(self):
        c=self.command("clear");raw=self.capture([0]*160)
        with self.assertRaises(ValueError): self.verify(c,self.receipt(c,raw))
    def test_clip_rejected(self):
        c=self.command("clear");raw=self.capture([-32768,32767]*80)
        with self.assertRaises(ValueError): self.verify(c,self.receipt(c,raw))
    def test_truncated(self):
        self.capture([1]*160);self.path.write_bytes(self.path.read_bytes()[:-2])
        with self.assertRaises(ValueError): inspect_pcm(self.path)
    def test_expired_receipt(self):
        c=self.command("clear");raw=self.capture([1]*160);r=self.receipt(c,raw)
        with self.assertRaises(ValueError): verify_capture(c,r,self.path,c["expires_at_ms"],MODEL)
