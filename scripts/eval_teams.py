"""Measure team-classification accuracy on a hand-labeled sample of player crops.

Step 1 - export crops from a clip (detection + tracking, one crop per track every N frames):
    uv run python scripts/eval_teams.py export data/videos/0bfacc_0.mp4 --max-frames 250

    -> data/eval/team_crops/unlabeled/*.jpg

Step 2 - label by hand: create folders `team_a/`, `team_b/` (and optionally `skip/`) next to
`unlabeled/` and drag each crop into the right one. Folder names are arbitrary: the score uses the
best matching between clusters and folders, because KMeans cluster ids have no meaning.

Step 3 - score each method:
    uv run python scripts/eval_teams.py score --method color
    uv run python scripts/eval_teams.py score --method siglip
"""

from __future__ import annotations

from itertools import permutations
from pathlib import Path

import cv2
import numpy as np
import typer

from galactik_football.core.config import PROJECT_ROOT, load_config
from galactik_football.core.teams import TeamClassifier

app = typer.Typer(no_args_is_help=True)
CROPS_DIR = PROJECT_ROOT / "data" / "eval" / "team_crops"
IMAGE_EXT = {".jpg", ".jpeg", ".png"}


@app.command()
def export(
    video: Path = typer.Argument(..., exists=True, dir_okay=False),
    max_frames: int = typer.Option(250, help="Frames to process."),
    every: int = typer.Option(25, help="Save a crop of each person every N processed frames."),
    out: Path = typer.Option(CROPS_DIR / "unlabeled"),
) -> None:
    """Detect + track people and save their crops for labeling."""
    from galactik_football.core.detection import Detector
    from galactik_football.core.tracking import Tracker
    from galactik_football.core.video import iter_frames

    cfg = load_config()
    detector = Detector(cfg["detection"])
    tracker = Tracker(cfg["tracking"], conf_threshold=cfg["detection"]["conf"])
    classes = cfg["detection"]["classes"]
    out.mkdir(parents=True, exist_ok=True)
    saved = 0
    for n, (idx, frame) in enumerate(iter_frames(video, 1, max_frames)):
        det = detector.detect(frame)
        people = tracker.update(det[det.class_id != detector.ball_id])
        if n % every or len(people) == 0:
            continue
        for i, tid in enumerate(people.tracker_id):
            if classes[int(people.class_id[i])] != "player":
                continue
            x1, y1, x2, y2 = people.xyxy[i].astype(int)
            crop = frame[max(0, y1) : y2, max(0, x1) : x2]
            if crop.shape[0] < cfg["teams"]["min_crop_height"]:
                continue
            cv2.imwrite(str(out / f"f{idx:05d}_t{int(tid):03d}.jpg"), crop)
            saved += 1
    typer.echo(f"saved {saved} crops to {out}. Now sort them into team_a/ and team_b/ folders.")


def _load_labeled(root: Path) -> tuple[list[np.ndarray], np.ndarray, list[str]]:
    folders = sorted(
        p for p in root.iterdir() if p.is_dir() and p.name not in {"unlabeled", "skip"}
    )
    if len(folders) != 2:
        raise typer.BadParameter(f"expected exactly 2 team folders in {root}, found {folders}")
    crops, labels = [], []
    for label, folder in enumerate(folders):
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in IMAGE_EXT:
                img = cv2.imread(str(f))
                if img is not None:
                    crops.append(img)
                    labels.append(label)
    return crops, np.array(labels), [f.name for f in folders]


def best_match_accuracy(truth: np.ndarray, pred: np.ndarray) -> float:
    """Accuracy under the best mapping of predicted cluster ids to true labels."""
    ids = sorted(set(truth.tolist()) | set(pred.tolist()))
    best = 0.0
    for perm in permutations(ids):
        mapping = dict(zip(ids, perm, strict=True))
        mapped = np.array([mapping[p] for p in pred])
        best = max(best, float((mapped == truth).mean()))
    return best


@app.command()
def score(
    method: str = typer.Option("color", help="siglip | color"),
    root: Path = typer.Option(CROPS_DIR),
) -> None:
    """Fit the unsupervised classifier on the labeled crops and report accuracy."""
    crops, truth, names = _load_labeled(root)
    typer.echo(
        f"{len(crops)} labeled crops: "
        + ", ".join(f"{n}={int((truth == i).sum())}" for i, n in enumerate(names))
    )
    cfg = load_config(overrides={"teams": {"method": method}})
    clf = TeamClassifier(cfg["teams"], cfg["detection"]["device"]).fit(crops)
    pred = clf.predict(crops)
    typer.echo(f"method={method}  accuracy={best_match_accuracy(truth, pred):.1%}")


if __name__ == "__main__":
    app()
