#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
out="${KALKI_OUTPUT_DIR:-/evidence}"
mkdir -p "$out"
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export LIBGL_ALWAYS_SOFTWARE=1
unset DISPLAY WAYLAND_DISPLAY
cases=(clear restricted duplicate absent decoy clear_with_decoy)
capture() (
  c="$1"
  n="$2"
  export ROS_DOMAIN_ID="$((66+n))"
  export GZ_PARTITION="kalki_camera_${c}_${RANDOM}_$$"
  world="$(mktemp --suffix=.sdf)"
  jobs=()
  cleanup() {
    for pid in "${jobs[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
    for pid in "${jobs[@]}"; do wait "$pid" 2>/dev/null || true; done
    rm -f "$world"
  }
  trap cleanup EXIT
  test ! -e "$out/$c.png"
  python3 fixture.py "$c" "$world"
  timeout --kill-after=3s 60s gz sim -s -r --headless-rendering "$world" > "$out/$c.gazebo.log" 2>&1 &
  jobs+=("$!")
  timeout --kill-after=3s 60s ros2 run ros_gz_bridge parameter_bridge --ros-args -p "config_file:=$PWD/bridge.yaml" > "$out/$c.bridge.log" 2>&1 &
  jobs+=("$!")
  if ! python3 capture.py "$c" "$out"; then
    tail -60 "$out/$c.gazebo.log" "$out/$c.bridge.log" >&2
    return 1
  fi
)
for i in "${!cases[@]}"; do capture "${cases[i]}" "$i"; done
python3 benchmark.py "$out"
