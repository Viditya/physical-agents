#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
out="${KALKI_OUTPUT_DIR:-/evidence}"
mkdir -p "$out"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export ROS_DOMAIN_ID="$((45 + $$ % 45))"
timeout --kill-after=3s 95s python3 node.py --image-topic /kalki/handoff_test/image \
  --output-topic /kalki/handoff_test/evidence --expected-frame handoff_camera_optical_frame \
  >"$out/camera-node.log" 2>&1 &
pid="$!"
cleanup() {
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
}
trap cleanup EXIT
python3 -m unittest discover -s . -v
if ! timeout 75s python3 acceptance_ros.py "$out"; then
  tail -60 "$out/camera-node.log" >&2
  exit 1
fi
