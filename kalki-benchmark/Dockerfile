FROM ros:lyrical-ros-base-resolute
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      "ros-${ROS_DISTRO}-ros-gz-bridge" \
      "ros-${ROS_DISTRO}-ros-gz-sim" \
      "ros-${ROS_DISTRO}-tf2-msgs" \
      "ros-${ROS_DISTRO}-sensor-msgs" \
      libegl-mesa0 libgl1-mesa-dri python3-pil fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /replay
COPY kalki-replay-phase2/inspection.py kalki-replay-phase2/replay.py kalki-replay-phase2/scene.svg ./kalki-replay-phase2/
COPY kalki-benchmark/benchmark.py kalki-benchmark/gallery.py kalki-benchmark/fixture.py kalki-benchmark/run.sh kalki-benchmark/capture.py kalki-benchmark/bridge.yaml ./kalki-benchmark/
ENV KALKI_OUTPUT_DIR=/evidence
CMD ["bash","kalki-benchmark/run.sh"]
