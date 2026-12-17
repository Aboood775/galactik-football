"""Team assignment.

Main method (DESIGN.md): player crops -> SigLIP embeddings -> UMAP -> KMeans(2).
Fallback: KMeans(2) on torso colour (non-grass pixels, Lab space). Much faster on CPU.

Rules:
- The classifier is fitted once, on crops sampled from the first `fit_seconds` of the video.
- Every track gets ONE team: majority vote over all of its sampled crops (no flickering colours).
- Goalkeepers wear a different kit, so they are not clustered: each goalkeeper joins the team
  whose players are, on average, closest to him on screen.
- Referees are excluded (team = REFEREE).
"""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from sklearn.cluster import KMeans

log = logging.getLogger(__name__)

UNKNOWN = -1
REFEREE = -2


@dataclass
class CropSample:
    track_id: int
    frame: int  # index into the processed-frame list
    cls_name: str
    crop: np.ndarray  # BGR
    anchor: tuple[float, float]  # bottom-centre of the box, pixels


# ----------------------------------------------------------------------------- features


def torso(crop: np.ndarray) -> np.ndarray:
    """Upper-body region of a person crop (skip head and legs)."""
    h, w = crop.shape[:2]
    return crop[int(0.15 * h) : int(0.55 * h), int(0.2 * w) : int(0.8 * w)]


def color_features(crops: Sequence[np.ndarray]) -> np.ndarray:
    """Mean Lab colour of the non-grass torso pixels of each crop -> (N, 3)."""
    feats = []
    for crop in crops:
        region = torso(crop)
        if region.size == 0:
            feats.append([0.0, 0.0, 0.0])
            continue
        hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
        grass = cv2.inRange(hsv, (35, 40, 40), (85, 255, 255)) > 0
        lab = cv2.cvtColor(region, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(float)
        keep = lab[~grass.reshape(-1)]
        feats.append((keep if len(keep) else lab).mean(axis=0).tolist())
    return np.array(feats, dtype=float)


class SiglipEmbedder:
    """SigLIP vision tower embeddings (pooled output) for a batch of BGR crops."""

    def __init__(self, model_name: str, device: str = "cpu", batch_size: int = 32) -> None:
        import torch
        from transformers import AutoImageProcessor, SiglipVisionModel

        self._torch = torch
        self.device = device
        self.batch_size = batch_size
        # image processor only: the text tokenizer is not needed (and needs sentencepiece)
        self.processor = AutoImageProcessor.from_pretrained(model_name)
        self.model = SiglipVisionModel.from_pretrained(model_name).to(device).eval()

    def __call__(self, crops: Sequence[np.ndarray]) -> np.ndarray:
        out = []
        for i in range(0, len(crops), self.batch_size):
            batch = [cv2.cvtColor(c, cv2.COLOR_BGR2RGB) for c in crops[i : i + self.batch_size]]
            inputs = self.processor(images=batch, return_tensors="pt").to(self.device)
            with self._torch.no_grad():
                pooled = self.model(**inputs).pooler_output
            out.append(pooled.cpu().numpy())
        return np.concatenate(out) if out else np.empty((0, 0))


# ----------------------------------------------------------------------------- classifier


class TeamClassifier:
    """Unsupervised 2-team classifier. `fit` on player crops, then `predict` -> 0 / 1."""

    def __init__(self, cfg: dict[str, Any], device: str = "cpu") -> None:
        method = cfg["method"]
        if method == "auto":  # SigLIP is ~10x slower than colour on a laptop CPU
            method = "color" if device == "cpu" else "siglip"
        self.method = method
        self.cfg = cfg
        self.device = device
        self._embedder: SiglipEmbedder | None = None
        self._reducer: Any = None
        self._kmeans = KMeans(n_clusters=2, n_init=10, random_state=0)

    def _features(self, crops: Sequence[np.ndarray]) -> np.ndarray:
        if self.method == "color":
            return color_features(crops)
        if self.method == "siglip":
            if self._embedder is None:
                self._embedder = SiglipEmbedder(
                    self.cfg["siglip_model"], self.device, self.cfg["batch_size"]
                )
            return self._embedder(crops)
        raise ValueError(f"unknown team method: {self.method}")

    def features(self, crops: Sequence[np.ndarray]) -> np.ndarray:
        """Raw features (colour or SigLIP). Compute once, then use *_features methods."""
        return self._features(crops)

    def fit_features(self, feats: np.ndarray) -> TeamClassifier:
        if len(feats) < 2:
            raise ValueError("need at least 2 player crops to find 2 teams")
        if self.method == "siglip" and len(feats) > 5:
            import umap

            self._reducer = umap.UMAP(
                n_components=self.cfg["umap_components"],
                n_neighbors=min(15, len(feats) - 1),
                random_state=0,
            )
            feats = self._reducer.fit_transform(feats)
        self._kmeans.fit(feats)
        return self

    def predict_features(self, feats: np.ndarray) -> np.ndarray:
        if len(feats) == 0:
            return np.empty(0, dtype=int)
        if self._reducer is not None:
            feats = self._reducer.transform(feats)
        return self._kmeans.predict(feats).astype(int)

    def fit(self, crops: Sequence[np.ndarray]) -> TeamClassifier:
        return self.fit_features(self.features(crops))

    def predict(self, crops: Sequence[np.ndarray]) -> np.ndarray:
        if len(crops) == 0:
            return np.empty(0, dtype=int)
        return self.predict_features(self.features(crops))


# ----------------------------------------------------------------------------- per-track logic


def majority_vote(track_ids: Sequence[int], labels: Sequence[int]) -> dict[int, int]:
    """Most common label per track (ties -> smallest label, deterministic)."""
    votes: dict[int, Counter[int]] = {}
    for t, lab in zip(track_ids, labels, strict=True):
        votes.setdefault(int(t), Counter())[int(lab)] += 1
    return {t: min(c, key=lambda lab: (-c[lab], lab)) for t, c in votes.items()}


def assign_goalkeepers(
    gk_positions: dict[int, np.ndarray], team_positions: dict[int, np.ndarray]
) -> dict[int, int]:
    """Each goalkeeper -> team whose mean player position is closest to the goalkeeper's mean."""
    centroids = {
        team: pts.mean(axis=0) for team, pts in team_positions.items() if len(pts) and team >= 0
    }
    result = {}
    for gk, pts in gk_positions.items():
        if not centroids or not len(pts):
            result[gk] = UNKNOWN
            continue
        mean = pts.mean(axis=0)
        result[gk] = min(centroids, key=lambda team: float(np.linalg.norm(mean - centroids[team])))
    return result


def torso_brightness(crop: np.ndarray) -> float:
    """Mean lightness of the shirt area (upper-middle of the box, away from grass and head)."""
    h, w = crop.shape[:2]
    torso = crop[int(h * 0.2) : int(h * 0.55), int(w * 0.25) : int(w * 0.75)]
    if torso.size == 0:
        return float("nan")
    lab = cv2.cvtColor(torso, cv2.COLOR_BGR2LAB)
    return float(lab[..., 0].mean())


def order_by_brightness(labels: np.ndarray, crops: Sequence[np.ndarray]) -> np.ndarray:
    """Swap the KMeans labels so team 0 is always the lighter kit.

    KMeans numbers its two clusters at random, so the same team could be blue in one clip
    and pink in the next. Tying the number to the shirt lightness keeps it stable.
    """
    labels = np.asarray(labels).copy()
    light = np.array([torso_brightness(c) for c in crops])
    means = [np.nanmean(light[labels == t]) if (labels == t).any() else np.nan for t in (0, 1)]
    if not np.isnan(means).any() and means[1] > means[0]:
        labels = 1 - labels
    return labels


def resolve_class(votes: Counter[str], gk_min_share: float = 0.5, gk_min_votes: int = 1) -> str:
    """Class of one track from its per-detection votes.

    The detector under-calls goalkeepers (often 'player' in most frames of a real keeper),
    so a track is a goalkeeper once at least `gk_min_share` of its votes (and `gk_min_votes`)
    say so, not only when goalkeeper is the majority. Referee and player use the majority.
    """
    total = sum(votes.values())
    if not total:
        return "player"
    gk = votes.get("goalkeeper", 0)
    if gk >= gk_min_votes and gk / total >= gk_min_share:
        return "goalkeeper"
    rest = Counter({k: v for k, v in votes.items() if k != "goalkeeper"})
    return rest.most_common(1)[0][0] if rest else "player"


def track_classes(
    samples: Sequence[CropSample], gk_min_share: float = 0.5, gk_min_votes: int = 1
) -> dict[int, str]:
    """Class name per track (a track can flicker between player/goalkeeper)."""
    votes: dict[int, Counter[str]] = {}
    for s in samples:
        votes.setdefault(s.track_id, Counter())[s.cls_name] += 1
    return {t: resolve_class(c, gk_min_share, gk_min_votes) for t, c in votes.items()}


def assign_teams(
    samples: Sequence[CropSample],
    fit_until_frame: int,
    cfg: dict[str, Any],
    device: str = "cpu",
    classifier: TeamClassifier | None = None,
) -> dict[int, int]:
    """track_id -> team (0 / 1), REFEREE, or UNKNOWN."""
    if not samples:
        return {}
    classes = track_classes(
        samples,
        float(cfg.get("goalkeeper_min_share", 0.5)),
        int(cfg.get("goalkeeper_min_votes", 1)),
    )
    players = [s for s in samples if classes[s.track_id] == "player"]
    if len(players) < 2:
        log.warning("not enough player crops (%d) to split teams", len(players))
        return {t: (REFEREE if c == "referee" else UNKNOWN) for t, c in classes.items()}

    clf = classifier or TeamClassifier(cfg, device)
    feats = clf.features([s.crop for s in players])  # embed every crop exactly once
    in_window = np.array([s.frame <= fit_until_frame for s in players])
    if in_window.sum() < cfg["min_fit_crops"]:
        in_window[:] = True  # short clip: fit on everything we have
    clf.fit_features(feats[in_window])
    labels = clf.predict_features(feats)
    if cfg.get("order", "brighter_first") == "brighter_first":
        labels = order_by_brightness(labels, [s.crop for s in players])
    teams = majority_vote([s.track_id for s in players], labels)

    team_pos: dict[int, list[tuple[float, float]]] = {0: [], 1: []}
    for s, lab in zip(players, labels, strict=True):
        team_pos[int(lab)].append(s.anchor)
    gk_pos: dict[int, list[tuple[float, float]]] = {}
    for s in samples:
        if classes[s.track_id] == "goalkeeper":
            gk_pos.setdefault(s.track_id, []).append(s.anchor)
    teams.update(
        assign_goalkeepers(
            {k: np.array(v) for k, v in gk_pos.items()},
            {k: np.array(v) for k, v in team_pos.items()},
        )
    )
    for t, c in classes.items():
        if c == "referee":
            teams[t] = REFEREE
        teams.setdefault(t, UNKNOWN)
    return teams
