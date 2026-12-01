"""Small transport-independent freshness and evidence stabilization contract."""
from dataclasses import dataclass
from math import hypot

from field_board import make_decision

@dataclass
class StreamGate:
    expected_frame: str
    max_age_ns: int = 500_000_000
    max_future_ns: int = 50_000_000
    timeout_ns: int = 1_000_000_000
    stable_frames: int = 3
    stable_radius: float = 10.0
    previous_stamp: int = 0
    last_good_stamp: int | None = None
    last_receipt: int | None = None
    run: int = 0
    anchor: tuple | None = None

    def reset_sequence(self):
        self.run=0
        self.anchor=None
        self.last_good_stamp=None

    def check_input(self, frame, stamp, now, receipt):
        self.last_receipt=receipt
        reason=None
        if frame!=self.expected_frame:
            reason="CAMERA_FRAME_MISMATCH"
        elif stamp<=0 or now<=0:
            reason="MISSING_CLOCK"
        elif stamp>now+self.max_future_ns:
            reason="FUTURE_FRAME"
        elif now-stamp>self.max_age_ns:
            reason="STALE_FRAME"
        elif stamp<=self.previous_stamp:
            reason="NONMONOTONIC_FRAME"
        if reason:
            self.reset_sequence()
        else:
            self.previous_stamp=stamp
        return reason

    def stabilize(self, result, stamp):
        if result["decision"]!="RECORD_EVIDENCE":
            self.reset_sequence()
            return result
        p=tuple(result["point_yx_1000"])
        if (self.anchor is None or self.last_good_stamp is None
                or stamp-self.last_good_stamp>self.timeout_ns
                or hypot(p[0]-self.anchor[0],p[1]-self.anchor[1])>self.stable_radius):
            self.run=0
            self.anchor=p
        self.run=min(self.stable_frames,self.run+1)
        self.last_good_stamp=stamp
        if self.run<self.stable_frames:
            return make_decision("AWAITING_STABLE_TARGET",metrics={**result["quality"],"stable_frames":self.run})
        return {**result,"quality":{**result["quality"],"stable_frames":self.run}}

    def watchdog(self, now):
        if self.last_receipt is None or now-self.last_receipt>self.timeout_ns:
            self.reset_sequence()
            return make_decision("CAMERA_TIMEOUT")
        return None
