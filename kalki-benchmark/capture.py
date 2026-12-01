"""Capture one RGB frame and one timestamped TF snapshot from a static Gazebo world."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

from PIL import Image
from benchmark import CASE_MARKERS, from_live_poses
from fixture import FRAME

def save_rgb(msg):
    types={"rgb8":("RGB","RGB"),"bgr8":("RGB","BGR"),"rgba8":("RGBA","RGBA")}
    if msg.encoding.lower() not in types:
        raise ValueError(f"Unsupported camera encoding: {msg.encoding}")
    if (msg.width,msg.height)!=(512,512):
        raise ValueError("Unexpected camera dimensions")
    mode,raw=types[msg.encoding.lower()]
    return Image.frombytes(mode,(msg.width,msg.height),bytes(msg.data),"raw",raw,msg.step,1).convert("RGB")


def stamp_ns(header):
    return header.stamp.sec*1_000_000_000 + header.stamp.nanosec


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("case",choices=CASE_MARKERS)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    import rclpy
    from rclpy.qos import DurabilityPolicy,QoSProfile,ReliabilityPolicy
    from sensor_msgs.msg import Image as ImageMessage
    from tf2_msgs.msg import TFMessage

    latest={"image":None,"pose":None}
    rclpy.init()
    node=rclpy.create_node("kalki_benchmark_capture")
    qos=QoSProfile(depth=5,reliability=ReliabilityPolicy.BEST_EFFORT,
                   durability=DurabilityPolicy.VOLATILE)
    def camera(msg):
        if stamp_ns(msg.header)>0:
            latest["image"]=(stamp_ns(msg.header),save_rgb(msg))
    def tf(msg):
        poses={}
        stamps=set()
        for t in msg.transforms:
            if t.header.frame_id.lstrip("/")!=FRAME:
                continue
            name=t.child_frame_id.replace("::","/").split("/")[-1]
            if name in poses:
                raise ValueError(f"Duplicate pose name: {name}")
            point=t.transform.translation
            poses[name]=[point.x,point.y,point.z]
            stamps.add(stamp_ns(t.header))
        if len(stamps)==1 and min(stamps)>0:
            from_live_poses(args.case,poses)
            latest["pose"]=(min(stamps),poses)
    node.create_subscription(ImageMessage,"/kalki/benchmark/image",camera,qos)
    node.create_subscription(TFMessage,"/kalki/benchmark/poses",tf,qos)
    try:
        deadline=time.monotonic()+35
        while time.monotonic()<deadline and rclpy.ok():
            rclpy.spin_once(node,timeout_sec=.25)
            img,pose=latest["image"],latest["pose"]
            if img is None or pose is None or abs(img[0]-pose[0])>150_000_000:
                continue
            path=args.out/(args.case+".png")
            img[1].save(path)
            meta={"source":"live_gazebo_camera_and_poses","image_sha256":sha256(path.read_bytes()).hexdigest(),
                  "image_sim_ns":img[0],"pose_sim_ns":pose[0],"poses_xyz_m":pose[1]}
            (args.out/(args.case+".json")).write_text(json.dumps(meta,indent=2)+"\n")
            print(f"Captured {args.case}: RGB + {len(pose[1])} fixture poses")
            return
        raise RuntimeError(f"Camera capture timed out (image={latest['image'] is not None}, poses={latest['pose'] is not None})")
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__=="__main__":
    main()
