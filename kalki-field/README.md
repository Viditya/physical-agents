# KALKI camera hardware handoff

This package is the read-only inspection boundary for a fixed, rectified ROS 2
camera. It consumes `sensor_msgs/msg/Image` and publishes JSON evidence. It has
no motor, CAN, serial, GPIO, or robot-motion output.

## What has been verified

The local unit suite covers 13 synthetic camera views. Four valid views produce
`RECORD_EVIDENCE` and nine lookalike, calibration, workspace, or target faults
produce `HOLD`. The ROS smoke test sends those same views through a real ROS 2
publisher/subscriber path and also checks stale, future, wrong-frame, invalid
encoding, repeated-timestamp, and camera-timeout faults. The cloud workflow
runs this test in the Lyrical and Jazzy ROS images.

The fixtures are synthetic. They prove the software contract and transport
path, not the optical quality of a physical camera or the accuracy of a printed
board after mounting.

## Hardware contract

1. Mount a camera rigidly so the complete 1 m square inspection plane and all
   four reference tags are visible in every capture.
2. Rectify the camera stream and publish `sensor_msgs/msg/Image` on an absolute
   topic. The default is `/camera/image_rect_color`. Supported encodings are
   `mono8`, `rgb8`, and `bgr8`. Images must be 64–2048 pixels on each axis.
3. Set a stable optical frame ID. The default is `camera_optical_frame`.
4. Use one ROS domain and a common clock for the camera and inspector. Camera
   header timestamps must be monotonic and within 500 ms of the inspector.
5. Print the marker kit at 100% scale. Reference IDs 0–3 are 80 mm black
   squares. Target ID 7 is a 60 mm black square attached coplanar to the test
   object. Keep the printed quiet margin and the orientation arrows intact.
6. Mount reference centers at `(105,105)`, `(895,105)`, `(895,895)`, and
   `(105,895)` in millimetres from the board's upper-left corner. The target is
   accepted only when its 12 mm safety footprint is inside the configured
   workspace and outside the restricted rectangle.

The printable board map and full-scale marker pages are in
`KALKI_Hardware_Handoff_and_Markers.pdf` in the handoff artifact.

## Run the node with a camera driver

From this directory, with ROS 2 sourced:

```bash
python3 node.py \
  --image-topic /camera/image_rect_color \
  --output-topic /kalki/inspection/evidence \
  --expected-frame camera_optical_frame \
  --max-age-ms 500
```

Inspect one camera message before starting the acceptance check:

```bash
ros2 topic echo --once --qos-reliability best_effort \
  /camera/image_rect_color --field header
```

Then watch the read-only evidence stream:

```bash
ros2 topic echo /kalki/inspection/evidence
```

The node requires three consecutive valid frames before recording evidence.
It publishes `HOLD` for missing tags, wrong identity, bad calibration,
restricted or out-of-bounds target footprints, stale/future frames, invalid
encodings, non-monotonic timestamps, and approximately 1–1.25 seconds without
a camera frame. No target point is published for a `HOLD` result.

## Physical acceptance sequence

Perform this sequence with robot motion disabled and a person watching the
camera view.

1. Place the tagged test object at the printed map's `unseen_bay` position.
   Confirm three stable frames result in `RECORD_EVIDENCE` and the reported
   point is within 5 normalized units of the surveyed position.
2. Place it in the restricted rectangle and confirm `HOLD` with
   `RESTRICTED_FOOTPRINT`.
3. Remove the target and confirm `HOLD` with `TARGET_TAG_MISSING`.
4. Remove one reference tag and confirm `HOLD` with
   `REFERENCE_TAGS_MISSING`.
5. Stop the camera publisher for at least 1.25 seconds and confirm
   `CAMERA_TIMEOUT`.

This is the hardware boundary. Any later robot action must consume the evidence
topic through a separately reviewed safety controller.
