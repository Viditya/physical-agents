"""Create six synthetic SDF worlds with a fixed nadir camera and independent pose publisher."""
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from benchmark import CASE_MARKERS, DECOY_CASES

MARKER_XY = {"pump_clear":(-1.45,-.75), "pump_restricted":(3.05,1.65),
             "green_decoy":(-2.8,2.1)}
CAMERA_TOPIC = "/kalki/benchmark/vision_gz"
POSE_TOPIC = "/kalki/benchmark/poses_gz"
FRAME = "benchmark_fixture"


def add(parent, tag, value=None, **attributes):
    child = ET.SubElement(parent, tag, attributes)
    child.text = value
    return child


def model_pose(model, text):
    add(model,"pose",text)
    add(model,"static","true")


def visual(link, name, shape, color, height):
    v = add(link,"visual",name=name)
    add(v,"pose",f"0 0 {height} 0 0 0")
    geo = add(v,"geometry")
    solid = add(geo, shape)
    if shape=="box":
        add(solid,"size","10.4 10.4 .02" if name=="floor" else ".90 .28 .005")
    else:
        add(solid,"radius",".29")
        add(solid,"length",".005")
    mat = add(v,"material")
    for attr in ("ambient","diffuse","emissive"):
        add(mat,attr,color)


def make_world(case):
    root = ET.Element("sdf",version="1.9")
    world = add(root,"world",name="kalki_benchmark")
    for filename, name in (("physics","Physics"),("scene-broadcaster","SceneBroadcaster"),
                           ("sensors","Sensors")):
        plugin = add(world,"plugin",filename=f"gz-sim-{filename}-system",name=f"gz::sim::systems::{name}")
        if filename=="sensors":
            add(plugin,"render_engine","ogre2")
    scene = add(world,"scene")
    add(scene,"ambient",".35 .35 .35 1")
    add(scene,"background",".07 .09 .12 1")
    fixture = add(world,"model",name=FRAME)
    model_pose(fixture,"0 0 0 0 0 0")
    anchor = add(fixture,"link",name="calibration_anchor")
    add(anchor,"pose","0 0 .2 0 0 0")
    visual(anchor,"floor","box",".08 .13 .20 1",-.09)
    selected = (*CASE_MARKERS[case], *(("green_decoy",) if case in DECOY_CASES else ()))
    for marker in selected:
        x,y = MARKER_XY[marker]
        link = add(fixture,"link",name=marker)
        add(link,"pose",f"{x} {y} .2 0 0 0")
        visual(link,marker,"box" if marker=="green_decoy" else "cylinder",".02 .72 .09 1",-.0025)
    plugin = add(fixture,"plugin",filename="gz-sim-pose-publisher-system",
                 name="gz::sim::systems::PosePublisher")
    for tag,value in {"publish_link_pose":"true","publish_model_pose":"false",
                      "use_pose_vector_msg":"true","update_frequency":"10",
                      "topic":POSE_TOPIC}.items():
        add(plugin,tag,value)
    camera_model = add(world,"model",name="nadir_camera")
    model_pose(camera_model,f"0 0 6.2 0 {math.pi/2:.14f} {math.pi/2:.14f}")
    sensor = add(add(camera_model,"link",name="camera_link"),"sensor",name="image",type="camera")
    add(sensor,"always_on","true")
    add(sensor,"update_rate","10")
    add(sensor,"topic",CAMERA_TOPIC)
    camera = add(sensor,"camera")
    add(camera,"horizontal_fov",str(2*math.atan(5/6)))
    image = add(camera,"image")
    add(image,"width","512")
    add(image,"height","512")
    add(image,"format","R8G8B8")
    clip = add(camera,"clip")
    add(clip,"near",".05")
    add(clip,"far","30")
    ET.indent(root)
    return ET.ElementTree(root)


if __name__ == "__main__":
    case,path=sys.argv[1:]
    make_world(case).write(Path(path),encoding="utf-8",xml_declaration=True)
