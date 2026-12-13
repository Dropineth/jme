"""Independent offline PCM file inspection; never plays sound or controls hardware.

A matching receipt and captured file establish file consistency, not proof of
model execution, physical silence, realtime operation, or device identity.
"""
import argparse
import hashlib
import io
import json
import math
import struct
import wave
from pathlib import Path
from .gates import require
from .music_bridge import is_digest, read, verify_receipt

MAX_CAPTURE_BYTES = 16 * 1024 * 1024
RATES = (16000, 22050, 24000, 32000, 44100, 48000, 96000)

def inspect_pcm(path):
    p = Path(path)
    require(p.is_file(), "capture missing")
    with p.open("rb") as stream:
        data = stream.read(MAX_CAPTURE_BYTES + 1)
    require(44 <= len(data) <= MAX_CAPTURE_BYTES, "capture size")
    require(data[:4] == b"RIFF" and data[8:12] == b"WAVE"
            and struct.unpack_from("<I", data, 4)[0] == len(data) - 8,
            "RIFF size or format")
    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            require(ch in (1, 2) and width == 2 and rate in RATES and w.getcomptype() == "NONE", "PCM16 mono/stereo required")
            require(0 < n <= 60 * rate, "capture duration")
            raw = w.readframes(n)
    except (EOFError, wave.Error, OSError) as exc:
        raise ValueError("invalid WAV") from exc
    require(len(raw) == n * ch * width, "truncated PCM")
    peak = nonzero = clipped = sumsq = 0
    for (v,) in struct.iter_unpack("<h", raw):
        peak = max(peak, abs(v)); nonzero += v != 0
        clipped += abs(v) >= 32767; sumsq += v * v
    return {"sample_rate":rate,"channels":ch,"sample_width":width,"frames":n,
            "duration_s":n/rate,"peak_abs":peak,"rms":math.sqrt(sumsq/(n*ch))/32768,
            "nonzero_samples":nonzero,"clipped_samples":clipped,
            "pcm_sha256":hashlib.sha256(raw).hexdigest(),"wav_sha256":hashlib.sha256(data).hexdigest()}

def verify_capture(command, receipt, path, now_ms, expected_model_sha256):
    verdict = verify_receipt(command, receipt, now_ms)
    require(receipt["engine_mode"] == "ENGINE_REPORTED", "mock receipt cannot prove captured audio")
    require(is_digest(expected_model_sha256) and receipt["model_sha256"] == expected_model_sha256,
            "declared model identity differs from approved manifest")
    observed = inspect_pcm(path)
    require(observed["clipped_samples"] == 0, "clipped PCM in bench capture")
    if command["audio_policy"] == "MUTE":
        require(observed["nonzero_samples"] == 0, "nonzero PCM in MUTE capture")
    else:
        require(observed["nonzero_samples"] > 0, "empty audio in generating command")
        require(receipt["rendered_pcm_frames"] == observed["frames"] and receipt["pcm_sha256"] == observed["pcm_sha256"],
                "receipt/capture mismatch")
    return {**verdict,"status":"PCM_FILE_CONSISTENT",
            "engine_evidence":"DECLARED_MODEL_IDENTITY_AND_CAPTURE_FILE_ONLY",
            "capture":observed,"model_digest_declared":expected_model_sha256,
            "physical_mute_verified":False,"live_model_execution_verified":False,
            "hardware_admission":"BLOCKED","production_admission":"BLOCKED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command");p.add_argument("receipt");p.add_argument("wav")
    p.add_argument("--now-ms",type=int,required=True)
    p.add_argument("--expected-model-sha256",required=True)
    a=p.parse_args()
    try:
        result=verify_capture(read(a.command),read(a.receipt),a.wav,a.now_ms,a.expected_model_sha256)
        print(json.dumps(result,indent=2,allow_nan=False));return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError,struct.error):
        print(json.dumps({"status":"REJECTED","hardware_admission":"BLOCKED","production_admission":"BLOCKED"}))
        return 1
if __name__=="__main__": raise SystemExit(main())
