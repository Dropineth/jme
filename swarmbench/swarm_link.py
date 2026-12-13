"""Authenticated, bounded, scenario-local transport reference for controlled host tests.

Not an RF implementation, localization estimator, PKI, or safety controller.
Keys are provisioned by the test harness, never written to reports.
"""
import hashlib
import hmac
import json
import math
import multiprocessing as mp
import socket
import time
from copy import deepcopy
from dataclasses import dataclass
from .gates import exact, finite, ident, ms, packet, require, validate_request, sanitize_peers

VERSION = "jme-link-0.1"
MAX_DATAGRAM = 1200
WIRE_BUDGET = 8192
FIELDS = set("version session_id scenario_id receiver_id sequence observation mac".split())

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def _pairs(items):
    result = {}
    for k, v in items:
        require(k not in result, "duplicate JSON key")
        result[k] = v
    return result

def _constant(value):
    raise ValueError("nonfinite JSON constant")

def decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_DATAGRAM, "datagram size")
    try:
        result = json.loads(raw.decode("ascii"), object_pairs_hook=_pairs,
                            parse_constant=_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("invalid JSON") from exc
    exact(result, FIELDS, "envelope")
    require(result["version"] == VERSION, "link version")
    require(all(ident(result[k]) for k in ("session_id","scenario_id","receiver_id")), "context")
    require(ms(result["sequence"]), "sequence")
    packet(result["observation"])
    tag = result["mac"]
    require(type(tag) is str and len(tag) == 64 and all(c in "0123456789abcdef" for c in tag), "MAC format")
    return result

def encode(observation, *, session_id, scenario_id, receiver_id, sequence, key):
    require(type(key) is bytes and len(key) >= 32, "key length")
    unsigned = {"version":VERSION,"session_id":session_id,"scenario_id":scenario_id,
                "receiver_id":receiver_id,"sequence":sequence,"observation":deepcopy(observation)}
    signed = {**unsigned, "mac":hmac.new(key,canonical(unsigned),hashlib.sha256).hexdigest()}
    data = canonical(signed)
    decode(data)
    return data

@dataclass(frozen=True)
class Transform:
    source_frame: str
    target_frame: str
    translation_m: tuple
    yaw_rad: float
    translation_sigma_m: float
    yaw_sigma_rad: float
    issued_ms: int
    valid_until_ms: int

    def apply(self, obs, now, target_frame):
        require(ident(self.source_frame) and ident(self.target_frame), "transform frame")
        require(self.source_frame == obs["frame_id"] and self.target_frame == target_frame, "unregistered frame")
        require(ms(self.issued_ms) and ms(self.valid_until_ms) and self.issued_ms <= obs["observed_at_ms"] <= now < self.valid_until_ms,
                "transform freshness")
        require(type(self.translation_m) is tuple and len(self.translation_m)==3 and all(finite(v,-1e6,1e6) for v in self.translation_m),
                "translation")
        require(finite(self.yaw_rad,-math.pi,math.pi) and finite(self.translation_sigma_m,0,1e3)
                and finite(self.yaw_sigma_rad,0,math.pi),"transform uncertainty")
        x,y,z=obs["position_m"]; dx,dy,dz=self.translation_m
        c,s=math.cos(self.yaw_rad),math.sin(self.yaw_rad)
        position=[c*x-s*y+dx,s*x+c*y+dy,z+dz]
        # First-order, independent-error fixture approximation, not measured covariance.
        sigma=math.hypot(obs["position_sigma_m"],self.translation_sigma_m,
                         math.hypot(x,y)*self.yaw_sigma_rad)
        normalized={**obs,"frame_id":target_frame,"position_m":position,"position_sigma_m":sigma}
        packet(normalized)
        return normalized

class Receiver:
    """One bounded receive-only case. Context/keys/transform registry are external."""
    def __init__(self, request, session_id, keys, transforms, *, target_center=(8.,0.,0.), roi_radius=2.):
        validate_request(request)
        require(not request["peer_observations"] and ident(session_id), "clean receive case")
        require(type(target_center) is tuple and len(target_center)==3 and all(finite(v,-1e6,1e6) for v in target_center),"target")
        require(finite(roi_radius,.01,1000),"ROI")
        self.request=deepcopy(request); self.session_id=session_id
        self.keys=dict(keys); self.transforms=dict(transforms)
        self.target_center=target_center; self.roi_radius=roi_radius
        self.received=0; self.bytes=0; self.budget_failed=False
        self.by_source={}; self.bad_sources=set(); self.reasons={}

    def _status(self, reason):
        self.reasons[reason]=self.reasons.get(reason,0)+1
        return reason

    def ingest(self, raw):
        self.received+=1
        self.bytes+=len(raw)
        if self.bytes>WIRE_BUDGET:
            self.budget_failed=True
            self.by_source.clear()
            return self._status("wire_budget")
        if self.budget_failed:
            return self._status("wire_budget")
        if not self.request["peer_link_available"]:
            return self._status("link_unavailable")
        try:
            e=decode(raw); m=e["observation"]; src=m["source_id"]
            key=self.keys.get(src)
            if type(key) is not bytes or len(key)<32:
                return self._status("unknown_source")
            unsigned={k:v for k,v in e.items() if k!="mac"}
            if not hmac.compare_digest(e["mac"], hmac.new(key,canonical(unsigned),hashlib.sha256).hexdigest()):
                return self._status("authentication")
            if (e["session_id"],e["scenario_id"],e["receiver_id"]) != (self.session_id,self.request["scenario_id"],self.request["agent_id"]):
                return self._status("context")
            if src==self.request["agent_id"]:
                return self._status("self")
            now=self.request["timestamp_ms"]
            if not m["observed_at_ms"]<=now<m["valid_until_ms"]:
                return self._status("freshness")
            if m["region_id"]!=self.request["target_region"]:
                return self._status("region")
            tf=self.transforms.get(src)
            if not isinstance(tf,Transform):
                return self._status("frame")
            try:
                normalized=tf.apply(m,now,self.request["frame_id"])
            except ValueError:
                return self._status("frame")
            if math.dist(normalized["position_m"],self.target_center)+normalized["position_sigma_m"]>self.roi_radius:
                return self._status("roi")
            if src in self.bad_sources:
                return self._status("conflict")
            previous=self.by_source.get(src)
            if previous is not None:
                if previous[0]==canonical(unsigned):
                    return self._status("duplicate")
                # One eligible observation per authenticated source per case.
                self.bad_sources.add(src); del self.by_source[src]
                return self._status("conflict")
            self.by_source[src]=(canonical(unsigned),normalized)
            return self._status("candidate")
        except (ValueError,TypeError,OverflowError,KeyError,RecursionError):
            return self._status("malformed")

    def finish(self):
        x=deepcopy(self.request)
        if not self.budget_failed and x["peer_link_available"]:
            x["peer_observations"]=[value[1] for _,value in sorted(self.by_source.items())]
            x["peer_observations"]=sanitize_peers(x)
        return x,{"received_datagrams":self.received,"received_bytes":self.bytes,
                  "accepted_observations":len(x["peer_observations"]),
                  "budget_failed":self.budget_failed,"ingress_reasons":dict(sorted(self.reasons.items()))}

def _sender(port, datagrams):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        for raw in datagrams:
            s.sendto(raw,("127.0.0.1",port))

def exchange(receiver, batches, timeout_s=3.):
    """Real OS UDP on loopback; each batch sent by its own spawned process.
    Input data, relative clocks, packet loss and poses are synthetic fixtures.
    """
    require(len(batches)<=8 and all(len(b)<=16 for b in batches),"batch size")
    require(finite(timeout_s,.1,15),"timeout")
    expected=sum(len(b) for b in batches)
    processes=[]
    ctx=mp.get_context("spawn")
    start=time.monotonic()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1",0)); port=s.getsockname()[1]
        try:
            for batch in batches:
                if batch:
                    p=ctx.Process(target=_sender,args=(port,batch));p.start();processes.append(p)
            deadline=start+timeout_s
            for _ in range(expected):
                left=deadline-time.monotonic()
                if left<=0: break
                s.settimeout(left)
                try:
                    raw,addr=s.recvfrom(65535)
                except socket.timeout:
                    break
                if addr[0]=="127.0.0.1": receiver.ingest(raw)
            for p in processes:
                p.join(max(0,deadline-time.monotonic()))
            if any(p.exitcode!=0 for p in processes):
                raise RuntimeError("sender process did not exit successfully")
        finally:
            for p in processes:
                if p.is_alive(): p.terminate();p.join()
                p.close()
    x, stats=receiver.finish()
    stats.update(sent_datagrams=expected, transport_missing=expected-stats["received_datagrams"],
                 sender_processes=len(processes), host_round_ms=round((time.monotonic()-start)*1000,3))
    return x,stats
