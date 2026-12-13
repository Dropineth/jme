"""Strict v0.1 wire validation for the v0.2 public replay suite.
No authenticated identity, radio, physical control or untrusted-code sandbox.
"""
import json
import math

REQUEST = set("schema_version scenario_id agent_id agent_type timestamp_ms frame_id pose_m pose_sigma_m target_region local_p_blocked local_visible peer_link_available native_safety_alert peer_observations".split())
PACKET = set("event_id source_id event_type frame_id region_id observed_at_ms valid_until_ms p_blocked position_m position_sigma_m".split())
RESPONSE = set("scenario_id p_blocked uncertainty audio_policy outgoing_messages".split())
DOMAINS = ("vehicle", "tunnel_robot", "uav")
AUDIO = ("NORMAL", "DUCK", "MUTE")

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def exact(obj, fields, name):
    require(type(obj) is dict and set(obj) == fields, "invalid " + name + " fields")

def ident(v):
    return type(v) is str and 0 < len(v) <= 128 and v.isascii() and all(c.isalnum() or c in "-_." for c in v)

def finite(v, lo, hi):
    return type(v) in (int, float) and lo <= v <= hi and math.isfinite(v)

def ms(v):
    return type(v) is int and 0 <= v <= 2**53 - 1

def xyz(v):
    return type(v) is list and len(v) == 3 and all(finite(z, -1e6, 1e6) for z in v)

def packet(m):
    exact(m, PACKET, "packet")
    require(all(ident(m[k]) for k in ("event_id","source_id","frame_id","region_id")), "invalid packet identity")
    require(m["event_type"] == "region_obstruction", "invalid event type")
    require(ms(m["observed_at_ms"]) and ms(m["valid_until_ms"]) and m["observed_at_ms"] < m["valid_until_ms"], "invalid event time")
    require(finite(m["p_blocked"], 0, 1) and xyz(m["position_m"]) and finite(m["position_sigma_m"], 0, 1e6), "invalid observation")

def validate_request(x):
    exact(x, REQUEST, "request")
    require(x["schema_version"] == "0.1.0" and x["agent_type"] in DOMAINS, "unsupported schema or domain")
    require(all(ident(x[k]) for k in ("scenario_id","agent_id","frame_id","target_region")), "invalid request identity")
    require(ms(x["timestamp_ms"]) and xyz(x["pose_m"]) and finite(x["pose_sigma_m"],0,1e6), "invalid ego pose or time")
    require(finite(x["local_p_blocked"],0,1), "invalid local probability")
    require(all(type(x[k]) is bool for k in ("local_visible","peer_link_available","native_safety_alert")), "invalid state flag")
    peers=x["peer_observations"]
    require(type(peers) is list and len(peers) <= 64, "invalid peer count")
    for m in peers:
        packet(m)
    require(len(json.dumps(peers,sort_keys=True,separators=(",",":"),allow_nan=False).encode()) <= 8192, "peer budget exceeded")
    return x

def sanitize_peers(x):
    """Reject mismatched/future/expired packets, exact duplicates and conflicts.
    Receive-only suite permits one eligible observation per source per query.
    Conflicting reuse of an event id or source discards all implicated observations.
    """
    validate_request(x)
    if not x["peer_link_available"]:
        return []
    unique = {}
    bad_ids, bad_sources = set(), set()
    for m in x["peer_observations"]:
        eid, src = m["event_id"], m["source_id"]
        if eid in unique and unique[eid] != m:
            bad_ids.add(eid)
            bad_sources.update((src, unique[eid]["source_id"]))
        else:
            unique[eid] = m
    sources = {}
    for eid,m in unique.items():
        if eid in bad_ids or m["source_id"] == x["agent_id"]:
            continue
        if m["frame_id"] != x["frame_id"] or m["region_id"] != x["target_region"]:
            continue
        if not m["observed_at_ms"] <= x["timestamp_ms"] < m["valid_until_ms"]:
            continue
        src=m["source_id"]
        if src in sources:
            bad_sources.add(src)
        else:
            sources[src]=m
    return [sources[k] for k in sorted(sources) if k not in bad_sources]

def validate_response(x, y):
    exact(y, RESPONSE, "response")
    require(y["scenario_id"] == x["scenario_id"], "scenario mismatch")
    require(finite(y["p_blocked"],0,1) and finite(y["uncertainty"],0,1), "invalid output probability")
    require(y["audio_policy"] in AUDIO, "invalid audio policy")
    require(type(y["outgoing_messages"]) is list and not y["outgoing_messages"], "receive-only task")
    require(not x["native_safety_alert"] or y["audio_policy"] == "MUTE", "native alert precedence")
    return y
