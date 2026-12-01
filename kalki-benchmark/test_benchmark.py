import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image, ImageDraw
from benchmark import (
    CASE_MARKERS, ROOT, detect, from_live_poses, load_captures, robobrain_points,
    score, summarize,
)
from fixture import MARKER_XY, make_world

def scene(markers):
    image=Image.new("RGB",(512,512),(10,30,46))
    d=ImageDraw.Draw(image)
    for marker in markers:
        x,y=MARKER_XY[marker]
        px,py=(500+100*x)*.512,(500-100*y)*.512
        box=(px-15,py-15,px+15,py+15)
        if marker=="green_decoy":
            d.rectangle((px-25,py-7,px+25,py+7),fill=(4,200,25))
        else:
            d.ellipse(box,fill=(4,200,25))
    return image

class BenchmarkTests(TestCase):
    def test_upstream_xy_order_and_fail_closed_format(self):
        self.assertEqual(robobrain_points(" [(355, 575), (805,335)] "),[[575,355],[335,805]])
        self.assertEqual(robobrain_points("[]"),[])
        for bad in ("Point: [(0,1)]","[(1001,0)]","[(0,0)] extra","[(0,0),(2.1,9)]"):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                robobrain_points(bad)

    def test_color_only_false_accepts_on_decoy(self):
        img=scene(["green_decoy"])
        preds=detect(img)
        row=score("decoy",[],preds,(ROOT/"scene.svg").read_bytes(),"test")
        self.assertTrue(row["results"]["color-only"]["false_accept"])
        self.assertEqual(row["results"]["color-and-shape"]["reason"],"MISSING_TARGET")

    def test_shape_preserves_both_real_candidates_without_ranking(self):
        preds=detect(scene(["pump_clear","pump_restricted"]))
        row=score("duplicate",[[575,355],[335,805]],preds,(ROOT/"scene.svg").read_bytes(),"test")
        self.assertEqual(row["results"]["color-and-shape"]["reason"],"AMBIGUOUS_TARGET")

    def test_single_target_projection_and_world_plane(self):
        preds=detect(scene(["pump_clear"]))
        truth=from_live_poses("clear",{"calibration_anchor":[0,0,.2],"pump_clear":[-1.45,-.75,.2]})
        row=score("clear",truth,preds,(ROOT/"scene.svg").read_bytes(),"test")
        self.assertLess(row["results"]["color-and-shape"]["singleton_error_norm"],2)
        with self.assertRaises(ValueError):
            from_live_poses("clear",{"calibration_anchor":[0,0,.2],"pump_clear":[-1.45,-.75,.3]})

    def test_fixture_contents_and_digest_binding(self):
        for case,markers in CASE_MARKERS.items():
            world=make_world(case)
            links={x.attrib["name"] for x in world.findall("./world/model[@name='benchmark_fixture']/link")}
            self.assertEqual(links,{"calibration_anchor",*markers,*(("green_decoy",) if case in {"decoy","clear_with_decoy"} else ())})
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            path=folder/"clear.png"
            scene(["pump_clear"]).save(path)
            (folder/"clear.json").write_text(json.dumps({"source":"live_gazebo_camera_and_poses",
                                                          "image_sha256":"bad"}))
            with self.assertRaisesRegex(ValueError,"digest"):
                load_captures(folder)
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertNotEqual(digest,"bad")

    def test_summary_counts_false_hold_separately(self):
        drawing=(ROOT/"scene.svg").read_bytes()
        rows=[score("decoy",[],{"baseline":[[500,450]]},drawing,"a"),
              score("clear",[[575,355]],{"baseline":[]},drawing,"b")]
        stats=summarize(rows,["baseline"])["baseline"]
        self.assertEqual((stats["false_accepts"],stats["hold_cases"],stats["false_holds"],stats["eligible_cases"]),(1,1,1,1))
        self.assertIsNone(stats["singleton_error_mean_norm"])

    def test_invalid_model_response_is_an_auditable_hold(self):
        row = score("clear", [[575,355]], {"model":None}, (ROOT/"scene.svg").read_bytes(), "digest")
        model = row["results"]["model"]
        self.assertEqual((model["decision"], model["reason"]),("HOLD","INVALID_MODEL_RESPONSE"))
        self.assertTrue(model["false_hold"])
        self.assertFalse(model["false_accept"])
        self.assertEqual(summarize([row],["model"])["model"]["invalid_responses"],1)
        absent = score("absent", [], {"model":[]}, (ROOT/"scene.svg").read_bytes(), "digest")
        self.assertEqual(absent["results"]["model"]["reason"],"MISSING_TARGET")
