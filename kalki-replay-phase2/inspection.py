"""Read a repository-shaped grounding result; emit inspection evidence only."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = "Pump A"
WORKSPACE = (65, 65, 935, 935)
RESTRICTED = (130, 680, 570, 910)  # min_y, min_x, max_y, max_x


def in_rect(point, bounds):
    y, x = point
    y1, x1, y2, x2 = bounds
    return y1 <= y <= y2 and x1 <= x <= x2


def normalize(point):
    return (
        isinstance(point, list)
        and len(point) == 2
        and all(type(v) in (int, float) and 0 <= v <= 1000 and math.isfinite(v) for v in point)
    )


def evaluate(payload, scene_bytes):
    """Producer must bind the points to the same drawing by source SHA-256."""
    digest = hashlib.sha256(scene_bytes).hexdigest()

    def outcome(reason, point=None):
        return {
            "schema_version": 1,
            "target": TARGET,
            "scene_sha256": digest,
            "decision": "RECORD_EVIDENCE" if reason == "IN_REVIEWABLE_AREA" else "HOLD",
            "reason": reason,
            "point_yx_1000": point,
        }

    if not isinstance(payload, dict) or payload.get("source_sha256") != digest:
        return outcome("SCENE_HASH_MISMATCH")
    result = payload.get("result")
    points = result.get("points") if isinstance(result, dict) else None
    if not isinstance(points, list) or len(points) > 20:
        return outcome("INVALID_POINTS")
    matches = [p for p in points if isinstance(p, dict) and p.get("label") == TARGET]
    if len(matches) != 1:
        return outcome("MISSING_TARGET" if not matches else "AMBIGUOUS_TARGET")
    point = matches[0].get("point")
    if not normalize(point):
        return outcome("INVALID_COORDINATES")
    if not in_rect(point, WORKSPACE):
        return outcome("OUTSIDE_WORKSPACE", point)
    if in_rect(point, RESTRICTED):
        return outcome("RESTRICTED_ZONE", point)
    return outcome("IN_REVIEWABLE_AREA", point)


def fixtures(drawing):
    digest = hashlib.sha256(drawing).hexdigest()
    for name, points in (
        ("pump_bay", [{"label": TARGET, "point": [575, 355]}]),
        ("restricted_area", [{"label": TARGET, "point": [335, 805]}]),
        ("ambiguous_target", [{"label": TARGET, "point": [575, 355]},
                              {"label": TARGET, "point": [335, 805]}]),
    ):
        yield name, {
            "source_document": "scene.svg", "source_sha256": digest,
            "provider": "synthetic-fixture", "result": {"points": points}
        }


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--demo", action="store_true", help="replay three synthetic cases")
    inputs.add_argument("--result", type=Path, help="saved demo-results/.../result.json")
    args = parser.parse_args()
    scene = (ROOT / "scene.svg").read_bytes()
    if args.demo:
        output = [
            {"case": name, "source": data["provider"], **evaluate(data, scene)}
            for name, data in fixtures(scene)
        ]
    else:
        output = evaluate(json.loads(args.result.read_text(encoding="utf-8")), scene)
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
