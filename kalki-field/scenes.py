"""Independent synthetic camera views, with known target geometry and fault labels."""
from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np

from field_board import REF, REF_SIZE, TARGET_ID, TARGET_SIZE, make_tag

W=960
H=760
FRONTAL=np.float32([[160,46],[802,46],[802,688],[160,688]])
OBLIQUE=np.float32([[212,83],[782,23],[875,667],[94,712]])
OBLIQUE2=np.float32([[140,103],[836,153],[745,701],[215,659]])

@dataclass(frozen=True)
class Case:
    name:str
    expected:str
    targets:tuple=((355,575),)
    view:str="front"
    lighting:str="normal"
    missing_ref:bool=False
    rotated_ref:bool=False
    decoy:bool=False
    bad_size:bool=False
    physical_xy:tuple|None=None


CASES=(
    Case("unseen_bay", "IN_REVIEWABLE_AREA", ((407,606),), physical_xy=(407,606)),
    Case("oblique_clear", "IN_REVIEWABLE_AREA", ((462,302),),"tilt",physical_xy=(462,302)),
    Case("dim_clear", "IN_REVIEWABLE_AREA", ((294,584),),"front","dim",physical_xy=(294,584)),
    Case("uneven_light_with_decoy", "IN_REVIEWABLE_AREA", ((302,499),),"tilt2","gradient",decoy=True,
         physical_xy=(302,499)),
    Case("round_lookalike", "TARGET_TAG_MISSING", (), "tilt",decoy=True),
    Case("empty_station", "TARGET_TAG_MISSING", (), "front"),
    Case("restricted_target", "RESTRICTED_FOOTPRINT", ((809,331),),"tilt2"),
    Case("overlap_boundary", "RESTRICTED_FOOTPRINT", ((653,328),),"tilt"),
    Case("insufficient_edge_margin", "WORKSPACE_MARGIN", ((98,490),)),
    Case("duplicate_target_id", "DUPLICATE_TARGET_TAG", ((321,491),(598,709)),"tilt"),
    Case("lost_reference", "REFERENCE_TAGS_MISSING", ((411,510),),"tilt",missing_ref=True),
    Case("rotated_reference", "CALIBRATION_RESIDUAL", ((411,510),),"front",rotated_ref=True),
    Case("incorrect_tag_size", "TARGET_TAG_SIZE", ((449,415),),"tilt2",bad_size=True),
)


def make_scene(case):
    board=np.full((1000,1000),206,dtype=np.uint8)
    cv2.rectangle(board,(680,130),(910,570),147,-1)
    cv2.rectangle(board,(180,475),(530,735),185,-1)
    def stamp(mid, x,y,side,rotate=False):
        u,v=x-side//2,y-side//2
        cv2.rectangle(board,(u-15,v-15),(u+side+14,v+side+14),241,-1)
        pixels=make_tag(mid,side)
        if rotate:
            pixels=np.rot90(pixels)
        board[v:v+side,u:u+side]=pixels
    for mid,(x,y) in REF.items():
        if mid==3 and case.missing_ref:
            continue
        stamp(mid,x,y,REF_SIZE,rotate=(mid==1 and case.rotated_ref))
    if case.decoy:
        cv2.circle(board,(309,258),57,92,-1)
        stamp(8,309,258,56)
    for x,y in case.targets:
        if case.bad_size:
            stamp(TARGET_ID,x,y,94)
        else:
            stamp(TARGET_ID,x,y,TARGET_SIZE)
    view={"front":FRONTAL,"tilt":OBLIQUE,"tilt2":OBLIQUE2}[case.view]
    h=cv2.getPerspectiveTransform(np.float32([[0,0],[999,0],[999,999],[0,999]]),view)
    frame=cv2.warpPerspective(board,h,(W,H),flags=cv2.INTER_LINEAR,borderValue=61)
    if case.lighting=="dim":
        frame=np.clip(frame.astype(float)*.43+15,0,255).astype(np.uint8)
    if case.lighting=="gradient":
        env=np.linspace(.55,1.21,W)
        frame=np.clip(frame.astype(float)*env[None,:]+7,0,255).astype(np.uint8)
    return np.ascontiguousarray(frame)
