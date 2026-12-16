"""Hand-label team possession on a clip, then score the pipeline before/after Phase 5.5.

1) Label (opens a window, one frame every --step frames):
       uv run python scripts/label_possession.py label data/videos/0bfacc_0.mp4
   Keys:  a = team in kit A has the ball     b = team in kit B
          n = nobody (ball in flight / out)  c = contested (50/50 duel)
          Backspace = previous frame         s = skip frame        q = save and quit
   Labels autosave to data/eval/possession/<video>.json. "A"/"B" are just the two kits: the
   score uses whichever mapping to the pipeline's team 0/1 fits best.

2) Run the pipeline on the same clip, then score:
       uv run python cli.py analyze data/videos/0bfacc_0.mp4 --out data/outputs/eval
       uv run python scripts/label_possession.py score data/eval/possession/0bfacc_0.json \
           data/outputs/eval/possession.json
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import typer

from galactik_football.core.config import PROJECT_ROOT

app = typer.Typer(no_args_is_help=True)
LABEL_DIR = PROJECT_ROOT / "data" / "eval" / "possession"
KEYS = {ord("a"): "a", ord("b"): "b", ord("n"): "n", ord("c"): "c"}


@app.command()
def label(
    video: Path = typer.Argument(..., exists=True, dir_okay=False),
    step: int = typer.Option(5, help="Label one frame every N frames."),
    max_frames: int = typer.Option(750, help="Stop after this frame (30 s at 25 fps)."),
    out: Path | None = typer.Option(None),
) -> None:
    out = out or LABEL_DIR / f"{video.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    labels: dict[str, str] = json.loads(out.read_text()) if out.exists() else {}
    cap = cv2.VideoCapture(str(video))
    frames = list(range(0, max_frames, step))
    i = next((k for k, f in enumerate(frames) if str(f) not in labels), 0)
    win = "label possession: a / b / n / c, Backspace=back, s=skip, q=quit"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    while 0 <= i < len(frames):
        f = frames[i]
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, img = cap.read()
        if not ok:
            break
        txt = f"frame {f}  ({i + 1}/{len(frames)})  current: {labels.get(str(f), '-')}"
        cv2.putText(img, txt, (20, 50), 0, 1.2, (0, 0, 0), 6)
        cv2.putText(img, txt, (20, 50), 0, 1.2, (255, 255, 255), 2)
        cv2.imshow(win, img)
        key = cv2.waitKey(0) & 0xFF
        if key == ord("q"):
            break
        if key == 8:
            i -= 1
            continue
        if key in KEYS:
            labels[str(f)] = KEYS[key]
            out.write_text(json.dumps(labels, indent=1))
        i += 1
    cv2.destroyAllWindows()
    out.write_text(json.dumps(labels, indent=1))
    typer.echo(f"{len(labels)} labels saved to {out}")


def score_predictions(labels: dict[int, str], pred_team: dict[int, int]) -> dict[str, float]:
    """Accuracy on frames labeled a/b, under the best mapping of {a, b} to {0, 1}.

    pred_team: original frame index -> predicted team (0 / 1, -1 = no decision).
    """
    pred_frames = np.array(sorted(pred_team))
    pairs = []
    for f, lab in labels.items():
        if lab not in ("a", "b") or len(pred_frames) == 0:
            continue
        nearest = int(pred_frames[np.argmin(np.abs(pred_frames - f))])
        pairs.append((lab, pred_team[nearest]))
    if not pairs:
        return {"labeled": 0, "accuracy": float("nan"), "decided": float("nan")}
    best = 0.0
    for mapping in ({"a": 0, "b": 1}, {"a": 1, "b": 0}):
        best = max(best, float(np.mean([mapping[lab] == p for lab, p in pairs])))
    return {
        "labeled": len(pairs),
        "accuracy": best,
        "decided": float(np.mean([p >= 0 for _, p in pairs])),
    }


def score_holder_state(
    labels: dict[int, str], holder_team: dict[int, int | None]
) -> dict[str, float]:
    """Frame-level 'who has it right now': label a/b -> a holder of that kit, n -> no holder.

    Harder than team possession (which carries the last holder through passes): it checks
    whether the method knows when the ball is at someone's feet versus travelling.
    holder_team: frame -> team of the holder, None when nobody holds it. Contested frames skipped.
    """
    frames = np.array(sorted(holder_team))
    pairs = []
    for f, lab in labels.items():
        if lab not in ("a", "b", "n") or len(frames) == 0:
            continue
        nearest = int(frames[np.argmin(np.abs(frames - f))])
        pairs.append((lab, holder_team[nearest]))
    if not pairs:
        return {"labeled": 0, "accuracy": float("nan")}
    best = 0.0
    for mapping in ({"a": 0, "b": 1}, {"a": 1, "b": 0}):
        ok = [(p is None) if lab == "n" else (p == mapping[lab]) for lab, p in pairs]
        best = max(best, float(np.mean(ok)))
    return {"labeled": len(pairs), "accuracy": best}


@app.command()
def score(labels_path: Path, possession_path: Path) -> None:
    """Compare hand labels with possession.json (robust 'team' vs simple 'simple_team')."""
    labels = {int(k): v for k, v in json.loads(labels_path.read_text()).items()}
    frames = json.loads(possession_path.read_text())["frames"]
    counts = {k: sum(v == k for v in labels.values()) for k in "abnc"}
    typer.echo(f"labels: {counts}")
    for key, name in (("simple_team", "Phase 5 (simple)"), ("team", "Phase 5.5 (robust)")):
        res = score_predictions(labels, {fr["frame"]: fr[key] for fr in frames})
        typer.echo(
            f"{name:20s} team possession {res['accuracy']:.1%} on {res['labeled']} frames "
            f"(decided {res['decided']:.0%})"
        )
    for holder_key, name in (
        ("simple_holder", "Phase 5 (simple)"),
        ("holder", "Phase 5.5 (robust)"),
    ):
        team_key = "holder_team"
        hold = {}
        for fr in frames:
            if fr[holder_key] is None:
                hold[fr["frame"]] = None
            elif holder_key == "holder":
                hold[fr["frame"]] = fr[team_key]
            else:  # simple holder: same team map as robust holders when known
                hold[fr["frame"]] = fr.get("simple_holder_team")
        res = score_holder_state(labels, hold)
        typer.echo(f"{name:20s} holder-now   {res['accuracy']:.1%} on {res['labeled']} frames")


if __name__ == "__main__":
    app()
