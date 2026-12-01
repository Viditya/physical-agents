"""Convert a read-only synthetic fixture's link poses into inspection decisions."""

from dataclasses import dataclass
import hashlib
import json
import math

from inspection import ROOT, TARGET, evaluate

FRAME = "inspection_rig"
ROS_TOPIC = "/kalki/inspection/fixture_poses"
FIXED_CASES = {
    "pump_bay": ("pump_clear",),
    "restricted_area": ("pump_restricted",),
    "ambiguous_target": ("pump_clear", "pump_restricted"),
}
REQUIRED = frozenset(FIXED_CASES["ambiguous_target"])
EXPECTED = {
    "pump_bay": ("RECORD_EVIDENCE", "IN_REVIEWABLE_AREA", [575, 355]),
    "restricted_area": ("HOLD", "RESTRICTED_ZONE", [335, 805]),
    "ambiguous_target": ("HOLD", "AMBIGUOUS_TARGET", None),
}
SOURCE_ROS = "gazebo_ground_truth_via_ros2"
SOURCE_OFFLINE = "offline_sdf_model_pose"


class InvalidBatch(ValueError):
    """The pose batch is incomplete or violates the fixture frame contract."""


@dataclass(frozen=True)
class PoseSample:
    parent: str
    child: str
    x: float
    y: float
    z: float


def world_to_drawing(x, y):
    """Map a 10m square centered at origin into [y,x], with north at image top."""
    if not math.isfinite(x) or not math.isfinite(y) or abs(x) > 5 or abs(y) > 5:
        raise InvalidBatch("Pose is outside the finite, calibrated drawing extent")
    return [round(500 - 100 * y, 8), round(500 + 100 * x, 8)]


def marker_poses(samples):
    markers = {}
    for item in samples:
        parts = item.child.lstrip("/").replace("::", "/").split("/")
        marker = parts[-1]
        if marker not in REQUIRED:
            continue
        if item.parent.lstrip("/") != FRAME or parts not in ([marker], [FRAME, marker]):
            raise InvalidBatch("Marker is not a direct child of inspection_rig")
        if marker in markers:
            raise InvalidBatch("Repeated marker frame in one snapshot")
        if not math.isfinite(item.z) or abs(item.z - 0.2) > 0.001:
            raise InvalidBatch("Marker elevation is outside the calibrated plane")
        markers[marker] = world_to_drawing(item.x, item.y)
    if markers.keys() != REQUIRED:
        raise InvalidBatch("Snapshot does not contain both fixture marker frames")
    return markers


def replay(samples, drawing, source):
    digest = hashlib.sha256(drawing).hexdigest()
    markers = marker_poses(samples)
    return [
        {
            "case": case,
            "source": source,
            "observations_yx_1000": [markers[marker] for marker in mask],
            **evaluate(
                {
                    "source_sha256": digest,
                    "result": {"points": [{"label": TARGET, "point": markers[marker]} for marker in mask]},
                },
                drawing,
            ),
        }
        for case, mask in FIXED_CASES.items()
    ]


def assert_expected(rows):
    if len(rows) != len(EXPECTED):
        raise AssertionError("Replay must emit exactly three decisions")
    actual = {
        row["case"]: (row["decision"], row["reason"], row["point_yx_1000"])
        for row in rows
    }
    if actual != EXPECTED:
        raise AssertionError(f"Unexpected decision trace: {actual!r}")


def run_offline():
    """Verify calibration and decisions by reading SDF link poses directly, without ROS."""
    from xml.etree import ElementTree

    model = ElementTree.parse(ROOT / "inspection_world.sdf").find(f"./world/model[@name='{FRAME}']")
    if model is None or [float(num) for num in model.findtext("pose", "").split()] != [0] * 6:
        raise InvalidBatch("The fixture model must share the drawing's origin and orientation")
    samples = []
    for link in model.findall("link"):
        pose = link.findtext("pose", "").split()
        if link.find("pose").get("relative_to"):
            raise InvalidBatch("Marker poses must be expressed in the model frame")
        x, y, z = map(float, pose[:3])
        samples.append(PoseSample(FRAME, f"{FRAME}/{link.attrib['name']}", x, y, z))
    rows = replay(samples, (ROOT / "scene.svg").read_bytes(), SOURCE_OFFLINE)
    assert_expected(rows)
    print(json.dumps(rows, indent=2, allow_nan=False))


if __name__ == "__main__":
    run_offline()
