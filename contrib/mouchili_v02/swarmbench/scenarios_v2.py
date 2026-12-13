"""Versioned heterogeneous public/private synthetic replay for v0.2.

Truth generation, sensor noise and network delivery use independent deterministic
random streams. Network choices therefore cannot reveal the hidden label.
"""
from hashlib import sha256
from math import cos, sin
from random import Random


def _seed(*parts):
    return int.from_bytes(sha256(":".join(map(str, parts)).encode()).digest()[:8], "big")


def _inverse_point(point, translation, yaw):
    x, y, z = point[0] - translation[0], point[1] - translation[1], point[2] - translation[2]
    return [cos(yaw) * x + sin(yaw) * y, -sin(yaw) * x + cos(yaw) * y, z]


def build_v2(seed=42, per_domain=8, split="public"):
    if not 1 <= per_domain <= 1000:
        raise ValueError("per_domain must be in 1..1000")
    if split not in {"public", "private"}:
        raise ValueError("split must be public or private")
    inputs, truth = [], {}
    for domain in ("vehicle", "tunnel_robot", "uav"):
        peer_types = {
            "vehicle": ("vehicle", "uav", "infrastructure"),
            "tunnel_robot": ("tunnel_robot", "uav", "infrastructure"),
            "uav": ("vehicle", "tunnel_robot", "infrastructure"),
        }[domain]
        for loss in (0, 30, 50):
            for k in range(per_domain):
                base = f"{split}-{domain}-{k:03}"
                sid = f"{base}-loss{loss}"
                sensor = Random(_seed(seed, base, "sensor"))
                network = Random(_seed(seed, base, "network", loss))
                now = 5000 + 100 * (k % 3)
                blocked = k % 2 == 0
                native = k % 11 == 0
                connected = k % 7 != 0
                visible = k % 5 == 0
                local = (sensor.uniform(.72, .94) if blocked else sensor.uniform(.06, .28)) if visible else sensor.uniform(.36, .64)
                ego_frame = f"frame-{domain}-ego-{k}"
                target = [8.0 + sensor.uniform(-1, 1), sensor.uniform(-1, 1), 0.0]
                team = [{"agent_id": f"{domain}-ego-{k}", "agent_type": domain, "frame_id": ego_frame}]
                transforms, candidates = [], []
                for j, peer_type in enumerate(peer_types):
                    source = f"{peer_type}-peer{j}-{k}"
                    frame = f"frame-{source}"
                    team.append({"agent_id": source, "agent_type": peer_type, "frame_id": frame})
                    translation = [sensor.uniform(-2, 2), sensor.uniform(-2, 2), 0.0]
                    yaw = sensor.uniform(-.2, .2)
                    transform_sigma = sensor.choice([.05, .1, .2])
                    transforms.append({"source_frame": frame, "target_frame": ego_frame,
                                       "translation_m": translation, "yaw_rad": yaw, "sigma_m": transform_sigma})
                    sigma = sensor.choice([.25, .5, 1.0, 1.5])
                    accurate = sensor.random() < {.25: .95, .5: .90, 1.0: .80, 1.5: .65}[sigma]
                    positive = blocked if accurate else not blocked
                    p = sensor.uniform(.70, .94) if positive else sensor.uniform(.06, .30)
                    position = _inverse_point(target, translation, yaw)
                    position[0] += sensor.uniform(-.1, .1)
                    observed = now - 100 - j * 80
                    candidates.append({
                        "event_id": f"{base}-event{j}", "source_id": source, "origin_id": source,
                        "event_type": "region_obstruction", "frame_id": frame, "region_id": "ahead",
                        "observed_at_ms": observed, "valid_until_ms": now + 900,
                        "p_blocked": round(p, 4), "position_m": position,
                        "position_sigma_m": sigma, "_delivery_base": observed + 50 + j * 20,
                    })
                peers = []
                for candidate in candidates:
                    # Loss and delay are independent of the label and sensor estimate.
                    if network.random() * 100 < loss:
                        continue
                    message = dict(candidate)
                    delivered = message.pop("_delivery_base") + int(network.random() * 80)
                    message["delivered_at_ms"] = delivered
                    peers.append(message)
                if connected and peers:
                    if k % 4 == 0:
                        peers.append(dict(peers[0]))  # exact duplicate
                    if k % 8 == 0:
                        conflict = dict(peers[0])
                        conflict["p_blocked"] = round(1 - conflict["p_blocked"], 4)
                        peers.append(conflict)  # contradictory event: both must be rejected
                    if k % 5 == 0:
                        stale = dict(peers[0])
                        stale.update(event_id=f"{base}-stale", observed_at_ms=now - 2000,
                                     valid_until_ms=now - 10, delivered_at_ms=now - 5)
                        peers.append(stale)
                    if k % 6 == 0:
                        wrong_region = dict(peers[0])
                        wrong_region.update(event_id=f"{base}-wrong-region", region_id="opposite")
                        peers.append(wrong_region)
                    if k % 9 == 0:
                        future = dict(peers[0])
                        future.update(event_id=f"{base}-future", observed_at_ms=now + 100,
                                      valid_until_ms=now + 900, delivered_at_ms=now + 150)
                        peers.append(future)
                request = {
                    "schema_version": "0.2.0", "scenario_id": sid,
                    "agent_id": f"{domain}-ego-{k}", "agent_type": domain,
                    "timestamp_ms": now, "frame_id": ego_frame,
                    "pose_m": [0.0, 0.0, 0.0], "pose_sigma_m": .2,
                    "target_region": "ahead", "target_position_m": target,
                    "local_p_blocked": round(local, 4), "local_visible": visible,
                    "peer_link_available": connected, "native_safety_alert": native,
                    "peer_observations": peers, "frame_transforms": transforms,
                    "network_profile": f"loss_{loss}", "team": team,
                }
                for item in request["peer_observations"]:
                    # Schema rejects NaN/non-finite values; generated vectors are rounded only after use.
                    item["position_m"] = [round(v, 6) for v in item["position_m"]]
                audio = "MUTE" if native else ("DUCK" if blocked or (not connected and not visible) else "NORMAL")
                inputs.append(request)
                truth[sid] = {"blocked": int(blocked), "audio_policy": audio,
                              "domain": domain, "loss_profile": loss, "case_key": base}
    return inputs, truth
