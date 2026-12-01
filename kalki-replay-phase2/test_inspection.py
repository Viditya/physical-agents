from copy import deepcopy
from unittest import TestCase

from inspection import ROOT, evaluate, fixtures


class InspectionTests(TestCase):
    def setUp(self):
        self.scene = (ROOT / "scene.svg").read_bytes()
        self.samples = dict(fixtures(self.scene))
        self.valid = self.samples["pump_bay"]

    def test_records_only_when_target_is_in_reviewable_area(self):
        result = evaluate(self.valid, self.scene)
        self.assertEqual(result["decision"], "RECORD_EVIDENCE")
        self.assertEqual(result["point_yx_1000"], [575, 355])

    def test_restricted_zone_and_boundary_hold(self):
        fixture = self.samples["restricted_area"]
        self.assertEqual(evaluate(fixture, self.scene)["reason"], "RESTRICTED_ZONE")
        fixture["result"]["points"][0]["point"] = [130, 680]
        self.assertEqual(evaluate(fixture, self.scene)["reason"], "RESTRICTED_ZONE")

    def test_yx_order_and_workspace_checked(self):
        fixture = deepcopy(self.valid)
        fixture["result"]["points"][0]["point"] = [335, 805]
        self.assertEqual(evaluate(fixture, self.scene)["reason"], "RESTRICTED_ZONE")
        fixture["result"]["points"][0]["point"] = [30, 300]
        self.assertEqual(evaluate(fixture, self.scene)["reason"], "OUTSIDE_WORKSPACE")

    def test_ambiguous_or_missing_target_holds(self):
        self.assertEqual(evaluate(self.samples["ambiguous_target"], self.scene)["reason"],
                         "AMBIGUOUS_TARGET")
        self.valid["result"]["points"] = []
        self.assertEqual(evaluate(self.valid, self.scene)["reason"], "MISSING_TARGET")

    def test_invalid_coordinates_hold_instead_of_clamping(self):
        for point in ([True, 355], [float("nan"), 355], [1100, 355],
                      [float("inf"), 355], [10**400, 355], ["575", 355], [575]):
            with self.subTest(point=point):
                self.valid["result"]["points"][0]["point"] = point
                result = evaluate(self.valid, self.scene)
                self.assertEqual(result["reason"], "INVALID_COORDINATES")
                self.assertIsNone(result["point_yx_1000"])

    def test_rejected_if_source_does_not_match(self):
        self.assertEqual(evaluate(self.valid, self.scene + b" ")["reason"],
                         "SCENE_HASH_MISMATCH")

    def test_wrong_result_shape_holds(self):
        for result in (None, {"points": {}}, {"points": [None] * 21}):
            self.valid["result"] = result
            self.assertEqual(evaluate(self.valid, self.scene)["reason"], "INVALID_POINTS")
