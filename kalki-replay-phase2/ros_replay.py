"""Wait for one complete Gazebo PosePublisher snapshot on ROS, then verify the cases."""

import argparse
import json
from pathlib import Path
import sys
import time

from inspection import ROOT
from replay import InvalidBatch, PoseSample, ROS_TOPIC, SOURCE_ROS, assert_expected, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=float, default=40)
    parser.add_argument("--output", type=Path, default=Path("live-trace.json"))
    args = parser.parse_args()
    if not 0 < args.wait_seconds <= 120:
        parser.error("--wait-seconds must be positive and at most 120")
    import rclpy
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from tf2_msgs.msg import TFMessage

    deadline = time.monotonic() + args.wait_seconds
    rclpy.init()
    node = rclpy.create_node("kalki_inspection_fixture_replay")
    rows = None
    last_error = "No pose messages received on " + ROS_TOPIC
    drawing = (ROOT / "scene.svg").read_bytes()

    def receive(msg):
        nonlocal rows, last_error
        if rows is not None:
            return
        samples = []
        for tf in msg.transforms:
            v = tf.transform.translation
            samples.append(PoseSample(tf.header.frame_id, tf.child_frame_id, v.x, v.y, v.z))
        try:
            rows = replay(samples, drawing, SOURCE_ROS)
        except InvalidBatch as exc:
            last_error = str(exc)

    qos = QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT,
                     durability=DurabilityPolicy.VOLATILE)
    sub = node.create_subscription(TFMessage, ROS_TOPIC, receive, qos)
    try:
        while rows is None and time.monotonic() < deadline and rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.25)
        if rows is None:
            print(f"Live replay failed: {last_error}", file=sys.stderr)
            return 1
        assert_expected(rows)
        temporary = args.output.with_suffix(".tmp.json")
        temporary.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(args.output)
        print(f"Gazebo to ROS 2: verified {len(rows)} inspection decisions")
        return 0
    finally:
        node.destroy_subscription(sub)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
