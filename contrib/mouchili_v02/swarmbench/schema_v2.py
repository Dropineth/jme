"""Strict JSON-boundary validation for the v0.2 candidate interface."""
from math import isfinite

SCHEMA_VERSION = "0.2.0"
AGENT_TYPES = {"vehicle", "tunnel_robot", "uav", "infrastructure"}
AUDIO_STATES = {"NORMAL", "DUCK", "MUTE"}
ROAD_STATES = {"unknown", "clear", "blocked"}

REQUEST_FIELDS = {
    "schema_version", "scenario_id", "agent_id", "agent_type", "timestamp_ms",
    "frame_id", "pose_m", "pose_sigma_m", "target_region", "target_position_m",
    "local_p_blocked", "local_visible", "peer_link_available", "native_safety_alert",
    "peer_observations", "frame_transforms", "network_profile", "team",
}
TEAM_FIELDS = {"agent_id", "agent_type", "frame_id"}
TRANSFORM_FIELDS = {"source_frame", "target_frame", "translation_m", "yaw_rad", "sigma_m"}
MESSAGE_FIELDS = {
    "event_id", "source_id", "origin_id", "event_type", "frame_id", "region_id",
    "observed_at_ms", "valid_until_ms", "p_blocked", "position_m", "position_sigma_m",
}
INCOMING_FIELDS = MESSAGE_FIELDS | {"delivered_at_ms"}
OUTPUT_FIELDS = {"scenario_id", "p_blocked", "uncertainty", "audio_policy", "fused_state", "outgoing_messages"}
FUSED_FIELDS = {"region_id", "status", "source_ids"}


def _exact_fields(obj, required, where):
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: expected object")
    keys = set(obj)
    if keys != required:
        raise ValueError(f"{where}: missing={sorted(required-keys)} unknown={sorted(keys-required)}")


def _string(value, where):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where}: expected non-empty string")


def _number(value, where, lo=None, hi=None):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{where}: expected finite number")
    if lo is not None and value < lo or hi is not None and value > hi:
        raise ValueError(f"{where}: outside [{lo},{hi}]")


def _integer(value, where, lo=0):
    if type(value) is not int or value < lo:
        raise ValueError(f"{where}: expected integer >= {lo}")


def _boolean(value, where):
    if type(value) is not bool:
        raise ValueError(f"{where}: expected boolean")


def _vector(value, where, length=3):
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"{where}: expected {length}-vector")
    for i, item in enumerate(value):
        _number(item, f"{where}[{i}]")


def validate_message(message, *, incoming, where="message"):
    _exact_fields(message, INCOMING_FIELDS if incoming else MESSAGE_FIELDS, where)
    for key in ("event_id", "source_id", "origin_id", "event_type", "frame_id", "region_id"):
        _string(message[key], f"{where}.{key}")
    _integer(message["observed_at_ms"], f"{where}.observed_at_ms")
    _integer(message["valid_until_ms"], f"{where}.valid_until_ms")
    if message["valid_until_ms"] <= message["observed_at_ms"]:
        raise ValueError(f"{where}: expiration must follow observation")
    if incoming:
        _integer(message["delivered_at_ms"], f"{where}.delivered_at_ms")
        if message["delivered_at_ms"] < message["observed_at_ms"]:
            raise ValueError(f"{where}: delivery precedes observation")
    _number(message["p_blocked"], f"{where}.p_blocked", 0, 1)
    _number(message["position_sigma_m"], f"{where}.position_sigma_m", 0)
    _vector(message["position_m"], f"{where}.position_m")


def validate_request(request):
    _exact_fields(request, REQUEST_FIELDS, "request")
    if request["schema_version"] != SCHEMA_VERSION:
        raise ValueError("request: unsupported schema_version")
    for key in ("scenario_id", "agent_id", "frame_id", "target_region", "network_profile"):
        _string(request[key], f"request.{key}")
    if request["agent_type"] not in AGENT_TYPES:
        raise ValueError("request.agent_type: unsupported agent")
    _integer(request["timestamp_ms"], "request.timestamp_ms")
    _vector(request["pose_m"], "request.pose_m")
    _vector(request["target_position_m"], "request.target_position_m")
    _number(request["pose_sigma_m"], "request.pose_sigma_m", 0)
    _number(request["local_p_blocked"], "request.local_p_blocked", 0, 1)
    for key in ("local_visible", "peer_link_available", "native_safety_alert"):
        _boolean(request[key], f"request.{key}")
    if not isinstance(request["team"], list) or len(request["team"]) < 2:
        raise ValueError("request.team: expected at least two agents")
    for i, member in enumerate(request["team"]):
        _exact_fields(member, TEAM_FIELDS, f"team[{i}]")
        _string(member["agent_id"], f"team[{i}].agent_id")
        _string(member["frame_id"], f"team[{i}].frame_id")
        if member["agent_type"] not in AGENT_TYPES:
            raise ValueError(f"team[{i}].agent_type: unsupported agent")
    if not isinstance(request["frame_transforms"], list):
        raise ValueError("request.frame_transforms: expected list")
    for i, transform in enumerate(request["frame_transforms"]):
        where = f"frame_transforms[{i}]"
        _exact_fields(transform, TRANSFORM_FIELDS, where)
        _string(transform["source_frame"], where + ".source_frame")
        _string(transform["target_frame"], where + ".target_frame")
        _vector(transform["translation_m"], where + ".translation_m")
        _number(transform["yaw_rad"], where + ".yaw_rad")
        _number(transform["sigma_m"], where + ".sigma_m", 0)
    if not isinstance(request["peer_observations"], list):
        raise ValueError("request.peer_observations: expected list")
    for i, message in enumerate(request["peer_observations"]):
        validate_message(message, incoming=True, where=f"peer_observations[{i}]")


def validate_output(output, request):
    _exact_fields(output, OUTPUT_FIELDS, "output")
    if output["scenario_id"] != request["scenario_id"]:
        raise ValueError("output: scenario binding mismatch")
    _number(output["p_blocked"], "output.p_blocked", 0, 1)
    _number(output["uncertainty"], "output.uncertainty", 0, 1)
    if output["audio_policy"] not in AUDIO_STATES:
        raise ValueError("output.audio_policy: unsupported state")
    _exact_fields(output["fused_state"], FUSED_FIELDS, "output.fused_state")
    if output["fused_state"]["region_id"] != request["target_region"]:
        raise ValueError("output.fused_state: wrong target region")
    if output["fused_state"]["status"] not in ROAD_STATES:
        raise ValueError("output.fused_state.status: unsupported status")
    if not isinstance(output["fused_state"]["source_ids"], list):
        raise ValueError("output.fused_state.source_ids: expected list")
    for i, source in enumerate(output["fused_state"]["source_ids"]):
        _string(source, f"output.fused_state.source_ids[{i}]")
    if not isinstance(output["outgoing_messages"], list):
        raise ValueError("output.outgoing_messages: expected list")
    for i, message in enumerate(output["outgoing_messages"]):
        validate_message(message, incoming=False, where=f"outgoing_messages[{i}]")
