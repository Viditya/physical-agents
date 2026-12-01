"""Read-only ROS 2 adapter: rectified Image in, evidence JSON out."""

import argparse
import json
from time import monotonic_ns

import cv2
import numpy as np

from field_board import MAX_DIMENSION, inspect, make_decision
from stream import StreamGate


def gray_image(height,width,encoding,step,data):
    enc=encoding.lower()
    channels={"mono8":1,"rgb8":3,"bgr8":3}.get(enc)
    if (not channels or not 64<=min(height,width)<=max(height,width)<=MAX_DIMENSION
            or not width*channels<=step<=width*channels+128 or len(data)!=height*step):
        raise ValueError("Invalid image encoding, shape or stride")
    row=np.frombuffer(bytes(data),dtype=np.uint8).reshape(height,step)[:,:width*channels]
    if channels==1:
        return np.ascontiguousarray(row)
    code=cv2.COLOR_RGB2GRAY if enc=="rgb8" else cv2.COLOR_BGR2GRAY
    return cv2.cvtColor(row.reshape(height,width,channels),code)


def main():
    import rclpy
    from rclpy.qos import DurabilityPolicy,QoSProfile,ReliabilityPolicy
    from rclpy.utilities import remove_ros_args
    from sensor_msgs.msg import Image
    from std_msgs.msg import String

    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image-topic",default="/camera/image_rect_color")
    parser.add_argument("--output-topic",default="/kalki/inspection/evidence")
    parser.add_argument("--expected-frame",default="camera_optical_frame")
    parser.add_argument("--max-age-ms",type=int,choices=range(100,2001),default=500,
                        metavar="100-2000")
    args=parser.parse_args(remove_ros_args()[1:])
    if (not args.image_topic.startswith("/") or not args.output_topic.startswith("/kalki/")
            or args.output_topic==args.image_topic or not args.expected_frame):
        parser.error("Use an absolute image topic, a separate /kalki/ evidence topic and nonempty frame")
    rclpy.init()
    node=rclpy.create_node("kalki_camera_inspector")
    gate=StreamGate(args.expected_frame,max_age_ns=args.max_age_ms*1_000_000)
    in_qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.BEST_EFFORT,
                      durability=DurabilityPolicy.VOLATILE)
    out_qos=QoSProfile(depth=1,reliability=ReliabilityPolicy.RELIABLE,
                       durability=DurabilityPolicy.VOLATILE)
    out=node.create_publisher(String,args.output_topic,out_qos)

    def publish(result, stamp=None):
        out.publish(String(data=json.dumps({**result,"camera_stamp_ns":stamp},allow_nan=False)))
        print(f"KALKI_CAMERA_DECISION {stamp} {result['reason']}",flush=True)

    def on_image(msg):
        stamp=msg.header.stamp.sec*1_000_000_000+msg.header.stamp.nanosec
        print(f"KALKI_CAMERA_FRAME {stamp} {msg.encoding}",flush=True)
        bad=gate.check_input(msg.header.frame_id,stamp,node.get_clock().now().nanoseconds,monotonic_ns())
        if bad:
            publish(make_decision(bad),stamp)
            return
        try:
            img=gray_image(msg.height,msg.width,msg.encoding,msg.step,msg.data)
            decision=inspect(img)
        except (ValueError,cv2.error):
            decision=make_decision("INVALID_IMAGE")
        if decision["decision"]=="RECORD_EVIDENCE":
            age=node.get_clock().now().nanoseconds-stamp
            if not -gate.max_future_ns<=age<=gate.max_age_ns:
                decision=make_decision("STALE_AFTER_PROCESSING")
        publish(gate.stabilize(decision,stamp),stamp)

    def on_tick():
        result=gate.watchdog(monotonic_ns())
        if result is not None:
            publish(result)

    node.create_subscription(Image,args.image_topic,on_image,in_qos)
    # Steady-clock timer still reports loss of images if a simulated ROS clock pauses.
    from rclpy.clock import Clock,ClockType
    node.create_timer(.25,on_tick,clock=Clock(clock_type=ClockType.STEADY_TIME))
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__=="__main__":
    main()
