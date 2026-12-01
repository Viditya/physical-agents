ARG ROS_BASE=ros:lyrical-ros-base-resolute
FROM ${ROS_BASE}
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      "ros-${ROS_DISTRO}-ros-gz-bridge" \
      "ros-${ROS_DISTRO}-ros-gz-sim" \
      "ros-${ROS_DISTRO}-tf2-msgs" \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /replay
COPY inspection.py scene.svg replay.py ros_replay.py inspection_world.sdf bridge.yaml run_headless.sh ./
ENV KALKI_OUTPUT_DIR=/evidence
CMD ["bash", "run_headless.sh"]
