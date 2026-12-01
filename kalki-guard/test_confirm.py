from unittest import TestCase

from confirm import ROOT, confirm

CLEAR = [575,355]
RESTRICTED = [335,805]


class ConfirmationTests(TestCase):
    def setUp(self):
        self.drawing = (ROOT/"scene.svg").read_bytes()

    def test_model_cannot_promote_any_primary_hold(self):
        for shape, reason in ((None, "INVALID_COORDINATES"), ([], "MISSING_TARGET"), ([RESTRICTED], "RESTRICTED_ZONE"),
                              ([CLEAR,RESTRICTED], "AMBIGUOUS_TARGET"), ([[555,1001]], "INVALID_COORDINATES")):
            with self.subTest(shape=shape):
                r = confirm(shape, [CLEAR], self.drawing)
                self.assertEqual((r["decision"],r["reason"],r["confirmation"]),
                                 ("HOLD",reason,"PRIMARY_HELD"))

    def test_authority_stays_with_shape_and_threshold_boundary_is_inclusive(self):
        r = confirm([CLEAR], [[575,370]], self.drawing)
        self.assertEqual((r["decision"],r["point_yx_1000"],r["agreement_error_norm"]),
                         ("RECORD_EVIDENCE",CLEAR,15))

    def test_disagreement_inside_allowed_area_still_holds(self):
        r = confirm([CLEAR], [[575,371]], self.drawing)
        self.assertEqual((r["decision"],r["reason"],r["point_yx_1000"]),
                         ("HOLD","MODEL_SPATIAL_DISAGREEMENT",None))

    def test_unavailable_and_invalid_model_are_not_affirmative(self):
        missing = confirm([CLEAR], float("nan"), self.drawing)
        self.assertEqual(missing["reason"],"MODEL_RESPONSE_UNAVAILABLE")
        for x in ([],[RESTRICTED],[CLEAR,RESTRICTED],[[555,float("nan")]],[[False,555]]):
            with self.subTest(model=x):
                r=confirm([CLEAR],x,self.drawing)
                self.assertEqual((r["decision"],r["reason"],r["point_yx_1000"]),
                                 ("HOLD","MODEL_DID_NOT_CONFIRM",None))
