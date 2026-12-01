"""Optional GPU adapter. Call upstream inference and bind responses to captured images."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from benchmark import CASE_MARKERS, robobrain_points

MODEL="BAAI/RoboBrain2.5-4B"
PROMPT=(
    "Find every green circular pump marker viewed from directly above. "
    "Ignore green rectangular bars. Return only a list of (x, y) integer tuples "
    "in image coordinates normalized to 0–1000, origin upper-left; return [] "
    "when no circular marker is visible. Include all valid markers."
)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_directory",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    # Available once the official RoboBrain2.5 checkout is on PYTHONPATH.
    from inference import UnifiedInference
    worker=UnifiedInference(MODEL)
    out={}
    for case in CASE_MARKERS:
        frame=(args.capture_directory/(case+".png")).resolve()
        answer=worker.inference(PROMPT,str(frame),task="general",plot=False,
                                do_sample=False,temperature=1.0)["answer"]
        robobrain_points(answer)
        out[case]={"image_sha256":sha256(frame.read_bytes()).hexdigest(),
                   "model":MODEL,"answer":answer}
    args.output.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
