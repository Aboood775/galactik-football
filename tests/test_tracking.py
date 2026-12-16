import numpy as np
import supervision as sv

from galactik_football.core.tracking import Tracker

CFG = {"track_buffer_frames": 30, "match_threshold": 0.8}


def _det(boxes: list[list[float]]) -> sv.Detections:
    return sv.Detections(
        xyxy=np.array(boxes, dtype=float),
        confidence=np.full(len(boxes), 0.9),
        class_id=np.full(len(boxes), 2),
    )


def test_ids_are_small_and_stable_for_moving_boxes():
    tracker = Tracker(CFG, conf_threshold=0.3)
    seen = []
    for t in range(8):
        dx = 3 * t
        out = tracker.update(_det([[100 + dx, 100, 140 + dx, 200], [400 - dx, 120, 440 - dx, 220]]))
        if len(out) == 2:
            order = np.argsort(out.xyxy[:, 0])
            seen.append(tuple(out.tracker_id[order]))
    assert seen, "tracker never confirmed both boxes"
    assert len(set(seen)) == 1  # same two IDs every frame
    assert set(seen[0]) == {1, 2}  # remapped to small display IDs


def test_empty_frame():
    tracker = Tracker(CFG, conf_threshold=0.3)
    assert len(tracker.update(sv.Detections.empty())) == 0
