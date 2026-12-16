"""YOLO detection wrapper returning `supervision.Detections` with our class ids.

Our classes (configs/default.yaml -> detection.classes): ball, goalkeeper, player, referee.
Works with the fine-tuned model (players.pt) and, until it exists, with a generic COCO model
where `person` -> player and `sports ball` -> ball.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import supervision as sv
from ultralytics import YOLO

from galactik_football.core.config import PROJECT_ROOT

log = logging.getLogger(__name__)

COCO_ALIASES = {"person": "player", "sports ball": "ball"}


def resolve_weights(cfg: dict[str, Any]) -> tuple[str, bool]:
    """Return (weights path or name, is_fallback)."""
    weights = PROJECT_ROOT / cfg["weights"]
    if weights.exists():
        return str(weights), False
    fallback = PROJECT_ROOT / cfg["fallback_weights"]
    fallback.parent.mkdir(parents=True, exist_ok=True)
    log.warning("weights %s not found, using generic model %s", weights, fallback.name)
    # Ultralytics downloads known asset names (e.g. yolo11n.pt) to this path if missing.
    return str(fallback), True


class Detector:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.classes: list[str] = list(cfg["classes"])
        self.ball_id = self.classes.index("ball")
        weights, self.is_fallback = resolve_weights(cfg)
        self.model = YOLO(weights)
        # map model class index -> our class index (or -1 to drop)
        model_names: dict[int, str] = self.model.names
        self._map = np.full(max(model_names) + 1, -1, dtype=int)
        for idx, name in model_names.items():
            ours = name if name in self.classes else COCO_ALIASES.get(name)
            if ours in self.classes:
                self._map[idx] = self.classes.index(ours)
        self._slicer: sv.InferenceSlicer | None = None
        ball_cfg = cfg["ball"]
        if ball_cfg["sliced_inference"]:
            w, h = ball_cfg["slice_wh"]
            self._slicer = sv.InferenceSlicer(
                callback=self._ball_callback,
                slice_wh=(w, h),
                overlap_wh=(int(w * ball_cfg["overlap_ratio"]), int(h * ball_cfg["overlap_ratio"])),
            )

    @property
    def weights_name(self) -> str:
        return Path(str(self.model.ckpt_path or "model")).name

    def _predict(self, image: np.ndarray, imgsz: int, conf: float) -> sv.Detections:
        result = self.model.predict(
            image, imgsz=imgsz, conf=conf, device=self.cfg["device"], verbose=False
        )[0]
        det = sv.Detections.from_ultralytics(result)
        if len(det) == 0:
            return det
        ours = self._map[det.class_id]
        det = det[ours >= 0]
        det.class_id = ours[ours >= 0]
        return det

    def _ball_callback(self, image: np.ndarray) -> sv.Detections:
        w, _ = self.cfg["ball"]["slice_wh"]
        det = self._predict(image, imgsz=w, conf=self.cfg["ball"]["conf"])
        return det[det.class_id == self.ball_id]

    def detect(self, frame: np.ndarray) -> sv.Detections:
        """Detect people + ball.

        Sliced inference (slow) runs only when the full-frame pass misses the ball.
        """
        det = self._predict(frame, imgsz=self.cfg["img_size"], conf=self.cfg["conf"])
        has_ball = bool((det.class_id == self.ball_id).any()) if len(det) else False
        if not has_ball and self._slicer is not None:
            ball = self._slicer(frame)
            if len(ball):
                det = sv.Detections.merge([det, ball])
        return det
