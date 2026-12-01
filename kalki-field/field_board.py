"""Known inspection board geometry and image-to-plane evidence policy."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/"kalki-replay-phase2"))
from inspection import ROOT, TARGET, WORKSPACE, RESTRICTED, evaluate

PROFILE = "inspection-board-v1"
REF = {0:(105,105), 1:(895,105), 2:(895,895), 3:(105,895)}
REF_SIZE = 80
TARGET_ID = 7
TARGET_SIZE = 60
MARGIN = 12
MAX_RMS = 4.0
MAX_RESIDUAL = 7.0
MIN_ANCHOR_COVERAGE = .08
MAX_DIMENSION = 2048
DRAWING = (ROOT/"scene.svg").read_bytes()
DRAWING_SHA = sha256(DRAWING).hexdigest()


def tag_codes():
    return cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def make_tag(marker_id, pixels):
    aruco = cv2.aruco
    fn = getattr(aruco, "generateImageMarker", None) or aruco.drawMarker
    return fn(tag_codes(), marker_id, pixels)


def corner_box(cx, cy, side):
    h=side/2
    return np.array([[cx-h,cy-h],[cx+h,cy-h],[cx+h,cy+h],[cx-h,cy+h]], dtype=np.float64)


def tag_corner_sets(gray):
    aruco=cv2.aruco
    factory=getattr(aruco,"DetectorParameters",None) or aruco.DetectorParameters_create
    options=factory()
    options.cornerRefinementMethod=aruco.CORNER_REFINE_SUBPIX
    options.errorCorrectionRate=.3
    dictionary=tag_codes()
    # The legacy function is stable across the OpenCV versions shipped by the
    # ROS images. Some OpenCV 4.6 builds segfault in the newer ArucoDetector
    # wrapper while processing the same valid frame.
    if hasattr(aruco,"detectMarkers"):
        corners, ids, _=aruco.detectMarkers(gray,dictionary,parameters=options)
    else:
        corners, ids, _=aruco.ArucoDetector(dictionary,options).detectMarkers(gray)
    return [] if ids is None else [(int(k),p.reshape(4,2).astype(np.float64))
                                    for k,p in zip(ids.flat,corners)]


def project(h, xy):
    a = np.c_[xy,np.ones(len(xy))]@h.T
    if not np.isfinite(a).all() or np.any(np.abs(a[:,2])<1e-9):
        raise ValueError("Invalid camera projection")
    return a[:,:2]/a[:,2,None]


def make_decision(reason, *, point=None, metrics=None):
    return {"schema_version":1,"profile":PROFILE,"target_id":TARGET_ID,
            "scene_sha256":DRAWING_SHA,
            "decision":"RECORD_EVIDENCE" if reason=="IN_REVIEWABLE_AREA" else "HOLD",
            "reason":reason,"point_yx_1000":point,"quality":metrics or {}}


def inspect(gray):
    if (not isinstance(gray,np.ndarray) or gray.dtype!=np.uint8 or gray.ndim!=2
            or min(gray.shape)<64 or max(gray.shape)>MAX_DIMENSION):
        return make_decision("INVALID_IMAGE")
    by_id={}
    for marker,p in tag_corner_sets(gray):
        if marker in {*REF,TARGET_ID}:
            if marker in by_id:
                return make_decision("DUPLICATE_TARGET_TAG" if marker==TARGET_ID else "DUPLICATE_REFERENCE_TAG")
            by_id[marker]=p
    if not set(REF).issubset(by_id):
        return make_decision("REFERENCE_TAGS_MISSING")
    centers=np.float32([np.mean(by_id[k], axis=0) for k in REF])
    coverage=cv2.contourArea(centers,oriented=True)/(gray.shape[0]*gray.shape[1])
    if not cv2.isContourConvex(centers) or coverage<MIN_ANCHOR_COVERAGE:
        return make_decision("CALIBRATION_GEOMETRY")
    source=np.concatenate([by_id[k] for k in REF])
    expected=np.concatenate([corner_box(*r,REF_SIZE) for r in REF.values()])
    h,_=cv2.findHomography(source,expected,method=0)
    if h is None:
        return make_decision("CALIBRATION_GEOMETRY")
    try:
        residual=np.linalg.norm(project(h,source)-expected,axis=1)
    except ValueError:
        return make_decision("CALIBRATION_GEOMETRY")
    rms=float(np.sqrt(np.mean(residual**2)))
    worst=float(np.max(residual))
    quality={"reference_coverage":round(coverage,4),"reprojection_rms_norm":round(rms,3),
             "reprojection_max_norm":round(worst,3)}
    if rms>MAX_RMS or worst>MAX_RESIDUAL:
        return make_decision("CALIBRATION_RESIDUAL",metrics=quality)
    if TARGET_ID not in by_id:
        return make_decision("TARGET_TAG_MISSING",metrics=quality)
    try:
        actual=project(h,by_id[TARGET_ID])
    except ValueError:
        return make_decision("INVALID_TARGET_PROJECTION",metrics=quality)
    sides=np.linalg.norm(np.roll(actual,-1,axis=0)-actual,axis=1)
    if np.any(sides<TARGET_SIZE*.72) or np.any(sides>TARGET_SIZE*1.28):
        return make_decision("TARGET_TAG_SIZE",metrics=quality)

    x1,y1=np.min(actual,axis=0)-MARGIN
    x2,y2=np.max(actual,axis=0)+MARGIN
    wy1,wx1,wy2,wx2=WORKSPACE
    if x1<wx1 or y1<wy1 or x2>wx2 or y2>wy2:
        return make_decision("WORKSPACE_MARGIN",metrics=quality)
    ry1,rx1,ry2,rx2=RESTRICTED
    if x1<=rx2 and x2>=rx1 and y1<=ry2 and y2>=ry1:
        return make_decision("RESTRICTED_FOOTPRINT",metrics=quality)
    x,y=actual.mean(axis=0)
    point=[float(y),float(x)]
    result=evaluate({"source_sha256":DRAWING_SHA,
                     "result":{"points":[{"label":TARGET,"point":point}]}},DRAWING)
    return make_decision(result["reason"],
                         point=[round(v,2) for v in point] if result["decision"]=="RECORD_EVIDENCE" else None,
                         metrics=quality)
