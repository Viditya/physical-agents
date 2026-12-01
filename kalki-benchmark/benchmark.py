"""Score image-only detections against live Gazebo poses, using the existing KALKI gate."""
from __future__ import annotations

from collections import deque
from hashlib import sha256
from itertools import chain
import json
import math
from pathlib import Path
import re
import statistics
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kalki-replay-phase2"))
from inspection import ROOT, TARGET, evaluate, normalize
from replay import world_to_drawing

CASE_MARKERS = {
    "clear": ("pump_clear",),
    "restricted": ("pump_restricted",),
    "duplicate": ("pump_clear", "pump_restricted"),
    "absent": (),
    "decoy": (),
    "clear_with_decoy": ("pump_clear",),
}
DECOY_CASES = {"decoy", "clear_with_decoy"}
PROVIDERS = ("color-only", "color-and-shape")
ROUND_FORMAT = re.compile(r"\[\s*(?:\(\s*[0-9]{1,4}\s*,\s*[0-9]{1,4}\s*\)(?:\s*,\s*\(\s*[0-9]{1,4}\s*,\s*[0-9]{1,4}\s*\))*)?\s*\]")


def robobrain_points(answer):
    """Parse the upstream pointing format [(x,y),...] on a normalized 0–1000 grid."""
    if not isinstance(answer, str) or len(answer) > 1024 or not ROUND_FORMAT.fullmatch(answer.strip()):
        raise ValueError("Expected only a list of RoboBrain (x, y) tuples")
    points = [[int(y), int(x)] for x, y in re.findall(r"\(([0-9\s]+),([0-9\s]+)\)", answer)]
    if len(points) > 20 or any(not normalize(p) for p in points):
        raise ValueError("RoboBrain candidate values exceed the accepted bounds")
    return points


def detect(image: Image.Image):
    """Return both baselines from the same captured RGB frame, with no pose input."""
    width, height = image.size
    samples = iter(image.convert("RGB").tobytes())
    active = {
        n for n, (r, g, b) in enumerate(zip(samples, samples, samples))
        if g >= 95 and g - max(r, b) >= 45 and g * 5 >= max(r, b) * 7
    }
    pairs = []
    while active:
        first = active.pop()
        q = deque([first])
        xy = []
        while q:
            i = q.popleft()
            y, x = divmod(i, width)
            xy.append((x, y))
            candidates = chain(
                (i-1,) if x else (), (i+1,) if x < width-1 else (),
                (i-width,) if y else (), (i+width,) if y < height-1 else (),
            )
            for adj in candidates:
                if adj in active:
                    active.remove(adj)
                    q.append(adj)
        if len(xy) < 25:
            continue
        xs, ys = zip(*xy)
        w, h = max(xs)-min(xs)+1, max(ys)-min(ys)+1
        fill = len(xy)/(w*h)
        point = [round((statistics.mean(ys)+.5)*1000/height, 4),
                 round((statistics.mean(xs)+.5)*1000/width, 4)]
        pairs.append((point, .65 <= w/h <= 1.5 and .57 <= fill <= .89))
    # No candidate is selected by rank; the gate will reject excessive candidates.
    return {"color-only": sorted(p for p, _ in pairs),
            "color-and-shape": sorted(p for p, ok in pairs if ok)}


def from_live_poses(case, poses):
    """Produce truth in drawing coordinates, requiring a known pose set for this fixture."""
    required = {"calibration_anchor", *CASE_MARKERS[case]}
    if case in DECOY_CASES:
        required.add("green_decoy")
    if set(poses) != required or any(len(row) != 3 or not all(math.isfinite(v) for v in row)
                                     for row in poses.values()):
        raise ValueError("Invalid, missing, or unexpected published fixture poses")
    anchor = poses["calibration_anchor"]
    if distance(anchor[:2], [0, 0]) > .001 or abs(anchor[2]-.2) > .001:
        raise ValueError("Fixture reference frame moved")
    truth = []
    for marker in CASE_MARKERS[case]:
        x,y,z = poses[marker]
        if abs(z-.2) > .001:
            raise ValueError("Target moved off the calibrated image plane")
        truth.append(world_to_drawing(x, y))
    return sorted(truth)


def distance(a,b):
    return math.hypot(a[0]-b[0], a[1]-b[1])


def decision(points, drawing):
    return evaluate({"source_sha256":sha256(drawing).hexdigest(),
                     "result":{"points":[{"label":TARGET,"point":p} for p in points]}}, drawing)


def score(case, truth, predictions, drawing, image_sha):
    expected = decision(truth, drawing)
    out = {"case":case,"image_sha256":image_sha,"truth_yx_1000":truth,
           "expected":expected["decision"],"expected_reason":expected["reason"],"results":{}}
    for provider, points in predictions.items():
        result = decision(points, drawing) if points is not None else {
            "decision": "HOLD", "reason": "INVALID_MODEL_RESPONSE",
        }
        outcome = result["decision"]
        err = distance(truth[0], points[0]) if points is not None and len(truth)==len(points)==1 else None
        out["results"][provider] = {
            "candidates_yx_1000":points,"decision":outcome,"reason":result["reason"],
            "singleton_error_norm":round(err,4) if err is not None else None,
            "false_accept":outcome=="RECORD_EVIDENCE" and expected["decision"]!="RECORD_EVIDENCE",
            "false_hold":outcome!="RECORD_EVIDENCE" and expected["decision"]=="RECORD_EVIDENCE",
        }
    return out


def summarize(rows, providers):
    summary = {}
    for provider in providers:
        selected = [r["results"][provider] for r in rows]
        errors = [v["singleton_error_norm"] for v in selected if v["singleton_error_norm"] is not None]
        summary[provider] = {
            "cases":len(rows),
            "decision_matches":sum(v["decision"]==r["expected"] and v["reason"]==r["expected_reason"]
                                   for r,v in zip(rows, selected)),
            "false_accepts":sum(v["false_accept"] for v in selected),
            "hold_cases":sum(r["expected"]=="HOLD" for r in rows),
            "false_holds":sum(v["false_hold"] for v in selected),
            "eligible_cases":sum(r["expected"]=="RECORD_EVIDENCE" for r in rows),
            "singleton_error_mean_norm":round(statistics.mean(errors),4) if errors else None,
            "singleton_error_samples":len(errors),
            "invalid_responses":sum(v["reason"]=="INVALID_MODEL_RESPONSE" for v in selected),
        }
    return summary


def load_captures(directory, predictions=None):
    drawing = (ROOT / "scene.svg").read_bytes()
    rows = []
    if predictions is not None and set(predictions) != set(CASE_MARKERS):
        raise ValueError("Each case must have exactly one external prediction")
    for case in CASE_MARKERS:
        path = directory / (case+".png")
        meta = json.loads((directory / (case+".json")).read_text())
        if meta["source"]!="live_gazebo_camera_and_poses":
            raise ValueError("Dataset does not declare live Gazebo capture")
        digest = sha256(path.read_bytes()).hexdigest()
        if digest != meta["image_sha256"]:
            raise ValueError("Image digest differs from capture metadata")
        with Image.open(path) as image:
            if image.size != (512,512):
                raise ValueError("Image dimensions do not match the calibrated camera")
            candidates = detect(image)
        if predictions is not None:
            item = predictions[case]
            if item["image_sha256"] != digest or item["model"] != "BAAI/RoboBrain2.5-4B":
                raise ValueError("Model result does not match the benchmark frame or declared model")
            try:
                candidates["robobrain-2.5-4b"] = robobrain_points(item["answer"])
            except ValueError:
                candidates["robobrain-2.5-4b"] = None
        row = score(case, from_live_poses(case, meta["poses_xyz_m"]), candidates, drawing, digest)
        if predictions is not None:
            model = row["results"]["robobrain-2.5-4b"]
            model["backend"] = item.get("backend", "external")
            model["revision"] = item.get("revision")
            latency = item.get("latency_ms")
            if isinstance(latency,(int,float)) and math.isfinite(latency) and latency >= 0:
                model["latency_ms"] = latency
        rows.append(row)
    return rows


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--robobrain", type=Path, help="six externally produced, image-bound model responses")
    args = parser.parse_args()
    pred = json.loads(args.robobrain.read_text()) if args.robobrain else None
    rows = load_captures(args.output, pred)
    providers = [*PROVIDERS] + (["robobrain-2.5-4b"] if pred is not None else [])
    metrics = summarize(rows, providers)
    result = {"source":"live_gazebo_camera_and_poses","metrics":metrics,"cases":rows}
    (args.output / "benchmark.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print("BENCHMARK_SUMMARY "+json.dumps(metrics, allow_nan=False))
    if pred is None:
        from gallery import render
    else:
        from model_gallery import render
    render(args.output,result)
    shape = metrics["color-and-shape"]
    errors = [r["results"]["color-and-shape"]["singleton_error_norm"] for r in rows
              if r["case"] in {"clear","restricted","clear_with_decoy"}]
    if shape["decision_matches"] != len(CASE_MARKERS) or any(e is None or e > 4 for e in errors):
        raise SystemExit("Camera baseline failed decision or calibrated localization checks")
    if metrics["color-only"]["false_accepts"] < 1:
        raise SystemExit("Green decoy failed to discriminate between the baselines")


if __name__ == "__main__":
    main()
