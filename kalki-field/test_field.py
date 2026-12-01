from math import hypot
import unittest

import numpy as np

from field_board import inspect, make_decision
from node import gray_image
from scenes import CASES, make_scene
from stream import StreamGate


class HoldoutTests(unittest.TestCase):
    def test_independent_camera_views(self):
        for case in CASES:
            with self.subTest(case=case.name):
                r=inspect(make_scene(case))
                self.assertEqual(r["reason"],case.expected)
                if case.physical_xy is None:
                    self.assertEqual(r["decision"],"HOLD")
                    self.assertIsNone(r["point_yx_1000"])
                else:
                    x,y=case.physical_xy
                    py,px=r["point_yx_1000"]
                    self.assertLess(hypot(x-px,y-py),5.0)

    def test_reject_invalid_image_before_detection(self):
        for frame in (None,np.zeros((64,64,3),dtype=np.uint8),
                      np.zeros((4,4),dtype=np.uint8),np.zeros((100,100),dtype=float)):
            self.assertEqual(inspect(frame)["reason"],"INVALID_IMAGE")

    def test_decode_checks_padded_rows_and_images(self):
        raw=bytes([27]*66)*64
        out=gray_image(64,64,"mono8",66,raw)
        self.assertEqual(out.shape,(64,64))
        self.assertTrue(np.all(out==27))
        with self.assertRaises(ValueError):
            gray_image(64,64,"jpeg",64,b"")
        with self.assertRaises(ValueError):
            gray_image(64,64,"mono8",64,raw)


class TemporalTests(unittest.TestCase):
    def test_freshness_and_clock_rollback_never_promote_a_frame(self):
        g=StreamGate("camera")
        now=10_000_000_000
        self.assertEqual(g.check_input("wrong",now,now,1),"CAMERA_FRAME_MISMATCH")
        self.assertEqual(g.check_input("camera",0,now,2),"MISSING_CLOCK")
        self.assertEqual(g.check_input("camera",now-1_000_000_000,now,3),"STALE_FRAME")
        self.assertEqual(g.check_input("camera",now+100_000_000,now,4),"FUTURE_FRAME")
        self.assertIsNone(g.check_input("camera",now,now,5))
        self.assertEqual(g.check_input("camera",now,now,6),"NONMONOTONIC_FRAME")
        self.assertEqual(g.watchdog(1_000_000_007)["reason"],"CAMERA_TIMEOUT")

    def test_steady_frames_required_and_fault_resets_window(self):
        g=StreamGate("camera")
        ok=make_decision("IN_REVIEWABLE_AREA",point=[500,300])
        away=make_decision("IN_REVIEWABLE_AREA",point=[520,300])
        self.assertEqual(g.stabilize(ok,10)["reason"],"AWAITING_STABLE_TARGET")
        self.assertEqual(g.stabilize(ok,20)["reason"],"AWAITING_STABLE_TARGET")
        self.assertEqual(g.stabilize(away,30)["reason"],"AWAITING_STABLE_TARGET")
        self.assertEqual(g.stabilize(away,40)["reason"],"AWAITING_STABLE_TARGET")
        self.assertEqual(g.stabilize(away,50)["decision"],"RECORD_EVIDENCE")
        self.assertEqual(g.stabilize(make_decision("TARGET_TAG_MISSING"),60)["decision"],"HOLD")
        self.assertEqual(g.stabilize(ok,70)["reason"],"AWAITING_STABLE_TARGET")
