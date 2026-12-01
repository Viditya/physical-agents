ARG ROS_BASE=ros:lyrical-ros-base-resolute
FROM ${ROS_BASE}
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-opencv python3-numpy \
       "ros-${ROS_DISTRO}-sensor-msgs" "ros-${ROS_DISTRO}-std-msgs" \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /replay
COPY kalki-replay-phase2/inspection.py kalki-replay-phase2/scene.svg ./kalki-replay-phase2/
COPY kalki-field/ ./kalki-field/
ENV KALKI_OUTPUT_DIR=/evidence
ENTRYPOINT ["/ros_entrypoint.sh"]
CMD ["python3", "kalki-field/node.py"]
