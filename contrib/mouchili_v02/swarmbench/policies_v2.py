"""Trusted v0.2 reference policies with direct-frame and uncertainty handling."""
from json import dumps
from math import cos, exp, sin, sqrt


def _canonical(message):
    return dumps(message, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _transform(message, request):
    candidates = [t for t in request["frame_transforms"]
                  if t["source_frame"] == message["frame_id"] and t["target_frame"] == request["frame_id"]]
    if len(candidates) != 1:
        return None
    t = candidates[0]
    x, y, z = message["position_m"]
    yaw = t["yaw_rad"]
    transformed = [cos(yaw) * x - sin(yaw) * y + t["translation_m"][0],
                   sin(yaw) * x + cos(yaw) * y + t["translation_m"][1],
                   z + t["translation_m"][2]]
    target = request["target_position_m"]
    distance = sqrt(sum((transformed[i] - target[i]) ** 2 for i in range(3)))
    total_sigma = sqrt(message["position_sigma_m"] ** 2 + t["sigma_m"] ** 2 + request["pose_sigma_m"] ** 2)
    tolerance = 1.0 + total_sigma
    if distance > tolerance:
        return None
    result = dict(message)
    result["position_m"] = transformed
    result["position_sigma_total"] = total_sigma
    return result


def eligible_v2(request):
    """Return valid direct observations; never silently repair identities or frames."""
    if not request["peer_link_available"]:
        return []
    now = request["timestamp_ms"]
    grouped = {}
    for message in request["peer_observations"]:
        if message["source_id"] != message["origin_id"]:
            continue  # multi-hop/origin attestation is outside v0.2
        if message["event_type"] != "region_obstruction" or message["region_id"] != request["target_region"]:
            continue
        if not (message["observed_at_ms"] <= message["delivered_at_ms"] <= now):
            continue
        if not now < message["valid_until_ms"]:
            continue
        grouped.setdefault(message["event_id"], []).append(message)
    eligible = []
    for messages in grouped.values():
        # Exact retransmissions deduplicate; contradictory copies invalidate the event.
        if len({_canonical(m) for m in messages}) != 1:
            continue
        transformed = _transform(messages[0], request)
        if transformed is not None:
            eligible.append(transformed)
    by_source = {}
    for message in eligible:
        by_source.setdefault(message["source_id"], []).append(message)
    # v0.2 accepts one current region event per direct source, not identity voting.
    return [messages[0] for messages in by_source.values() if len(messages) == 1]


def audio_v2(request, probability):
    if request["native_safety_alert"]:
        return "MUTE"
    if not request["peer_link_available"] and not request["local_visible"]:
        return "DUCK"
    return "DUCK" if probability >= .55 else "NORMAL"


def output_v2(request, probability, sources):
    status = "blocked" if probability >= .55 else ("clear" if probability <= .45 else "unknown")
    return {
        "scenario_id": request["scenario_id"], "p_blocked": round(probability, 8),
        "uncertainty": round(1 - abs(2 * probability - 1), 8),
        "audio_policy": audio_v2(request, probability),
        "fused_state": {"region_id": request["target_region"], "status": status,
                        "source_ids": [request["agent_id"]] + sorted(sources)},
        "outgoing_messages": [],
    }


def local_only_v2(request):
    return output_v2(request, request["local_p_blocked"], [])


def basic_fusion_v2(request):
    peers = eligible_v2(request)
    values = [request["local_p_blocked"]] + [m["p_blocked"] for m in peers]
    return output_v2(request, sum(values) / len(values), [m["source_id"] for m in peers])


def uncertainty_fusion_v2(request):
    """Bounded evidence fusion: age/uncertainty weighting without logit overconfidence."""
    peers = eligible_v2(request)
    local_weight = 1 if request["local_visible"] else .45
    weighted_sum = local_weight * request["local_p_blocked"]
    total_weight = local_weight
    for message in peers:
        age = request["timestamp_ms"] - message["observed_at_ms"]
        weight = exp(-age / 2000) / (1 + message["position_sigma_total"] ** 2)
        weighted_sum += weight * message["p_blocked"]
        total_weight += weight
    probability = weighted_sum / total_weight
    return output_v2(request, probability, [m["source_id"] for m in peers])


POLICIES_V2 = {
    "local_only": local_only_v2,
    "basic_fusion": basic_fusion_v2,
    "uncertainty_fusion": uncertainty_fusion_v2,
}
