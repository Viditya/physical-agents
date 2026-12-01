#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
for cmd in ros2 gz python3 timeout; do
  if ! command -v "$cmd" >/dev/null; then
    printf '%s is missing; source the ROS 2 environment before running.\n' "$cmd" >&2
    exit 2
  fi
done
unset DISPLAY WAYLAND_DISPLAY
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export ROS_DOMAIN_ID="${KALKI_ROS_DOMAIN_ID:-$((30 + $$ % 65))}"
export GZ_PARTITION="kalki_inspection_$$_${RANDOM}"
out="${KALKI_OUTPUT_DIR:-$PWD/run-output}"
mkdir -p "$out"
rm -f "$out/live-trace.json" "$out/live-trace.tmp.json"
jobs=()
cleanup() {
  for pid in "${jobs[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
  for pid in "${jobs[@]}"; do wait "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
timeout --kill-after=4s 70s gz sim -s -r "$PWD/inspection_world.sdf" >"$out/gazebo.log" 2>&1 &
jobs+=("$!")
timeout --kill-after=4s 70s ros2 run ros_gz_bridge parameter_bridge --ros-args -p "config_file:=$PWD/bridge.yaml" >"$out/bridge.log" 2>&1 &
jobs+=("$!")
if ! python3 ros_replay.py --wait-seconds 40 --output "$out/live-trace.json"; then
  tail -35 "$out/gazebo.log" "$out/bridge.log" >&2
  exit 1
fi
