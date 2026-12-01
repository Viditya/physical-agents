import contextlib
import io
import json
import math
from unittest import TestCase

from inspection import ROOT
from replay import (
    EXPECTED, InvalidBatch, PoseSample, SOURCE_OFFLINE, assert_expected, replay,
    run_offline, world_to_drawing,
)


class ReplayTests(TestCase):
    def setUp(self):
        self.drawing = (ROOT / "scene.svg").read_bytes()
        self.samples = [
            PoseSample("inspection_rig", "inspection_rig/pump_clear", -1.45, -0.75, 0.2),
            PoseSample("inspection_rig", "inspection_rig/pump_restricted", 3.05, 1.65, 0.2),
        ]

    def test_simulation_world_layout_reproduces_three_expected_results(self):
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            run_offline()
        rows = json.loads(capture.getvalue())
        self.assertEqual(set(EXPECTED), {row["case"] for row in rows})
        self.assertTrue(all(row["source"] == SOURCE_OFFLINE for row in rows))
        self.assertEqual(rows[2]["observations_yx_1000"], [[575, 355], [335, 805]])

    def test_north_and_east_axes_match_drawing_convention(self):
        self.assertEqual(world_to_drawing(-5, 5), [0, 0])
        self.assertEqual(world_to_drawing(5, -5), [1000, 1000])
        for xy in ((5.01, 0), (0, -5.01), (math.nan, 0), (0, math.inf)):
            with self.subTest(xy=xy), self.assertRaises(InvalidBatch):
                world_to_drawing(*xy)

    def test_incomplete_duplicate_and_wrong_frame_batches_are_rejected(self):
        clean, restricted = self.samples
        for batch in ([], [clean], [clean, restricted, clean],
                      [clean, PoseSample("world", "pump_restricted", 3.05, 1.65, 0.2)],
                      [clean, PoseSample("inspection_rig", "pump_restricted", 3.05, 1.65, 1)],
                      [clean, PoseSample("inspection_rig", "other/pump_restricted", 3.05, 1.65, 0.2)]):
            with self.subTest(batch=batch), self.assertRaises(InvalidBatch):
                replay(batch, self.drawing, SOURCE_OFFLINE)

    def test_scope_separator_accepted_and_case_labels_stable(self):
        clean, restricted = self.samples
        gz_name = PoseSample(clean.parent, "inspection_rig::pump_clear", clean.x, clean.y, clean.z)
        assert_expected(replay([restricted, gz_name], self.drawing, SOURCE_OFFLINE))

    def test_changed_positions_cannot_pass_live_acceptance(self):
        _, restricted = self.samples
        tampered = PoseSample("inspection_rig", "pump_clear", 3.05, 1.65, 0.2)
        with self.assertRaises(AssertionError):
            assert_expected(replay([tampered, restricted], self.drawing, SOURCE_OFFLINE))
