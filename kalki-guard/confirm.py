"""Evaluate a read-only confirmation policy around the existing inspection gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kalki-benchmark"))
from benchmark import CASE_MARKERS, decision, distance, load_captures
from inspection import ROOT

MAX_DISAGREEMENT_NORM = 15.0
OFFICIAL_MODEL_REV = "dc2235050da60d0edbdc47e0c756a596f8d48814"
MODEL_KEY = "robobrain-2.5-4b"


def confirm(shape_points, model_points, drawing):
    """A model can veto, but cannot override a primary HOLD or set the recorded point."""
    primary = decision(shape_points if isinstance(shape_points, list) else [None], drawing)
    if primary["decision"] != "RECORD_EVIDENCE":
        return {**primary, "confirmation": "PRIMARY_HELD", "agreement_error_norm": None}

    def hold(reason):
        return {**primary, "decision": "HOLD", "reason": reason,
                "point_yx_1000": None, "confirmation": "NOT_CONFIRMED",
                "agreement_error_norm": None}

    if not isinstance(model_points, list):
        return hold("MODEL_RESPONSE_UNAVAILABLE")
    model = decision(model_points, drawing)
    if model["decision"] != "RECORD_EVIDENCE":
        return {**hold("MODEL_DID_NOT_CONFIRM"), "model_gate_reason": model["reason"]}
    diff = distance(primary["point_yx_1000"], model["point_yx_1000"])
    if diff > MAX_DISAGREEMENT_NORM:
        return {**hold("MODEL_SPATIAL_DISAGREEMENT"), "agreement_error_norm": diff}
    return {**primary, "confirmation": "AGREED", "agreement_error_norm": diff}


def evaluate_capture(captures, model_path):
    drawing = (ROOT / "scene.svg").read_bytes()
    predictions = json.loads(model_path.read_text(encoding="utf-8"))
    if set(predictions) != set(CASE_MARKERS) or any(
        p.get("revision") != OFFICIAL_MODEL_REV or p.get("backend") != "transformers-cpu-bf16"
        for p in predictions.values()
    ):
        raise ValueError("Expected all six responses from the pinned official CPU run")
    cases = []
    for row in load_captures(captures, predictions):
        sources = row["results"]
        primary, model = sources["color-and-shape"], sources[MODEL_KEY]
        result = confirm(primary["candidates_yx_1000"], model["candidates_yx_1000"], drawing)
        cases.append({"case":row["case"],"image_sha256":row["image_sha256"],
                      "expected":row["expected"],"expected_reason":row["expected_reason"],
                      "model_suggested":model["decision"],"primary_suggested":primary["decision"],
                      "guarded":result})
    holds = [row for row in cases if row["expected"]=="HOLD"]
    records = [row for row in cases if row["expected"]=="RECORD_EVIDENCE"]
    summary = {
        "cases":len(cases),
        "decision_and_reason_matches":sum((r["guarded"]["decision"], r["guarded"]["reason"])
                                          ==(r["expected"],r["expected_reason"]) for r in cases),
        "model_false_accepts":sum(r["model_suggested"]=="RECORD_EVIDENCE" for r in holds),
        "guarded_false_accepts":sum(r["guarded"]["decision"]=="RECORD_EVIDENCE" for r in holds),
        "guarded_false_holds":sum(r["guarded"]["decision"]=="HOLD" for r in records),
        "expected_holds":len(holds),
        "expected_records":len(records),
        "blocked_model_false_accept_cases":[r["case"] for r in holds
            if r["model_suggested"]=="RECORD_EVIDENCE" and r["guarded"]["decision"]=="HOLD"],
    }
    return {"mode":"offline_replay_of_live_jetty_and_official_model_artifacts",
            "model_revision":OFFICIAL_MODEL_REV,
            "policy":{"max_disagreement_norm":MAX_DISAGREEMENT_NORM,
                      "recorded_point_authority":"color-and-shape"},
            "summary":summary,"cases":cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("model_responses", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = evaluate_capture(args.captures, args.model_responses)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print("CONFIRMATION_SUMMARY "+json.dumps(result["summary"]))
    expected = {"cases":6, "decision_and_reason_matches":6, "model_false_accepts":2,
                "guarded_false_accepts":0, "guarded_false_holds":0, "expected_holds":4,
                "expected_records":2, "blocked_model_false_accept_cases":["absent","decoy"]}
    if result["summary"] != expected:
        raise SystemExit("Original fixed fixture no longer reproduces the reference comparison")


if __name__=="__main__":
    main()
