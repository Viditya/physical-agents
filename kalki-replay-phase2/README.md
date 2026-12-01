# KALKI Physical Agent Studio - headless inspection replay

The simulation hosts a fixed two-marker fixture. Gazebo publishes one timestamped Pose_V snapshot and a one-way bridge converts it to a ROS 2 TFMessage. The replay checks that both marker frames were seen in the same batch, projects meters into the existing drawing coordinate system, and evaluates the inspection policy with one, the other, and both markers. It fails if the expected decisions or positions change. The three cases use scripted observation masks; this verifies the data and decision path, not object detection or model performance.

| Case | Normalized points [y, x] | Decision |
| --- | --- | --- |
| Pump bay | [575, 355] | RECORD_EVIDENCE |
| Restricted area | [335, 805] | HOLD: RESTRICTED_ZONE |
| Both points claim Pump A | [575, 355], [335, 805] | HOLD: AMBIGUOUS_TARGET |

## What has been verified

- Offline: 12 unit and calibration tests passed. Run `python replay.py > offline-trace.json` to save the decisions from the SDF file.
- Live ROS/Gazebo: both cloud lanes passed in [GitHub Actions](https://github.com/Viditya/physical-agents/actions/runs/46564182657). A live run must receive real bridged poses; the script has no offline fallback and writes `live-trace.json` only after all three cases pass.
- No hardware, model endpoints, rendering, or external models are used.

## Run it in a cloud runner

The primary stack is **ROS 2 Lyrical / Gazebo Jetty** using the official ROS Ubuntu 26.04 image. **ROS 2 Jazzy / Gazebo Harmonic** on Ubuntu 24.04 is a separate compatibility lane. The included workflow builds and runs both and attaches separate evidence. Put the folder at `kalki-replay-phase2/` in the repository and move its `.github/workflows/inspection-replay.yml` to the repository's workflow directory.

From this folder, on a machine with Docker:

```bash
mkdir -p evidence
docker build -t kalki-replay .
docker run --rm -v "$PWD/evidence:/evidence" kalki-replay
```

On a native Jazzy / Lyrical install with `ros_gz`, source the distribution's `setup.bash` then run `bash run_headless.sh`. If you only have Python 3, use `python -m unittest -v` and `python replay.py` from this folder.

## Technical direction (2026-12-01)

- [Official Gazebo/ROS pairing](https://gazebosim.org/docs/jetty/ros_installation/): Lyrical/Jetty is the recommended baseline for a new Ubuntu 26.04 environment, while Jazzy/Harmonic remains a supported compatibility target.
- [Gazebo release track](https://gazebosim.org/docs/latest/releases/): Rotary is experimental. Defer it until the stable workflow is green; use it as a non-blocking canary only when there is a specific upstream feature to validate.
- [Gazebo's ROS 2 Simulation Interfaces](https://gazebosim.org/docs/latest/ros2_sim_interfaces/): the next reproducibility upgrade is to launch the simulator paused, reset and step it through a known sequence, and capture exact simulator time in the evidence.
- [BAAI RoboOS](https://github.com/FlagOpen/RoboOS) is an orchestration reference. Keep a replaceable observation provider and let KALKI own the independent deterministic decision layer. After the bridge is green, compare [RoboBrain 2.5](https://github.com/FlagOpen/RoboBrain2.5) pointing against Gazebo truth before adding any orchestration dependency. Measure normalized localization error, false accepts, and abstentions. Keep action models outside the inspection path.
- [November Gazebo PMC update](https://discourse.openrobotics.org/t/gazebo-pmc-meeting-minutes-2026-11-02/59501): the kinematic-mode backports to Jetty and the [multi-robot simulation project](https://discourse.openrobotics.org/t/gsoc-2026-scalable-multi-robot-simulation-in-ros-2-and-gazebo/59454) are useful for future mobile and multi-agent fixtures. Verify landed and released features before depending on them.
- [Open Robotics on LinkedIn](https://www.linkedin.com/posts/open-source-robotics-foundation_ros-activity-7463625697857589248-6be0) led to the official Lyrical documentation. The current release docs take precedence over dates in older announcements.
