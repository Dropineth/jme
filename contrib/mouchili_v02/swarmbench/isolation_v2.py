"""POSIX subprocess boundary with hard wall timeout and resource limits.

This is a reference isolation harness, not a network/filesystem sandbox. Only the
trusted in-repository worker is wired to policies. Arbitrary miner packages need a
separate reviewed container/VM boundary before competition use.
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _limits(cpu_seconds, memory_bytes, output_bytes):
    def apply():
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        resource.setrlimit(resource.RLIMIT_FSIZE, (output_bytes, output_bytes))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    return apply


def run_json_subprocess(command, payload, *, timeout_ms=250, cpu_seconds=1,
                        memory_bytes=128 * 1024 * 1024, output_bytes=1024 * 1024,
                        cwd=ROOT):
    if os.name != "posix":
        return {"ok": False, "error": "POSIX resource limits required"}
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0", "LANG": "C.UTF-8"}
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
            cwd=cwd, env=env, text=True, start_new_session=True,
            preexec_fn=_limits(cpu_seconds, memory_bytes, output_bytes),
        )
        try:
            process.communicate(json.dumps(payload, allow_nan=False), timeout=timeout_ms / 1000)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return {"ok": False, "error": "hard_wall_timeout"}
        except (BrokenPipeError, ValueError) as exc:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            return {"ok": False, "error": f"runner_io:{type(exc).__name__}"}
        stdout.seek(0)
        raw = stdout.read(output_bytes + 1)
        stderr.seek(0)
        error_text = stderr.read(8192)
        if process.returncode != 0:
            return {"ok": False, "error": f"worker_exit_{process.returncode}", "stderr": error_text[-2000:]}
        if len(raw) > output_bytes:
            return {"ok": False, "error": "output_limit"}
        try:
            result = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            return {"ok": False, "error": f"invalid_worker_json:{type(exc).__name__}"}
        return {"ok": True, "output": result}


def run_reference_isolated(policy, request, *, timeout_ms=250):
    if policy not in {"local_only", "basic_fusion", "uncertainty_fusion"}:
        return {"ok": False, "error": "unapproved_reference_policy"}
    return run_json_subprocess(
        [sys.executable, "-m", "swarmbench.miner_worker", policy], request,
        timeout_ms=timeout_ms,
    )
