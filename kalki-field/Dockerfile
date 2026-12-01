ARG ROS_BASE=ros:lyrical-ros-base-resolute
FROM ${ROS_BASE}
RUN python3 -c "import urllib.request; urllib.request.urlretrieve('https://bootstrap.pypa.io/get-pip.py', '/tmp/get-pip.py')" \
    && python3 /tmp/get-pip.py --break-system-packages --no-warn-script-location \
    && python3 -m pip install --break-system-packages --no-cache-dir --no-deps \
       opencv-contrib-python-headless==4.11.0.86 \
    && rm -f /tmp/get-pip.py
WORKDIR /replay
COPY kalki-replay-phase2/inspection.py kalki-replay-phase2/scene.svg ./kalki-replay-phase2/
COPY kalki-field/ ./kalki-field/
ENV KALKI_OUTPUT_DIR=/evidence
ENTRYPOINT ["/ros_entrypoint.sh"]
CMD ["python3", "kalki-field/node.py"]
