"""Ball track cleaning: pick one ball per frame, reject outliers, interpolate short gaps.

Positions are an (N, 2) float array, one row per processed frame, NaN where the ball is missing.
Units are whatever the caller uses (pixels now, meters once the homography exists).
"""

from __future__ import annotations

import numpy as np


def pick_ball(centers: np.ndarray, confidences: np.ndarray) -> np.ndarray:
    """Return the most confident ball center (2,) or [nan, nan] if there is none."""
    if len(centers) == 0:
        return np.array([np.nan, np.nan])
    return np.asarray(centers[int(np.argmax(confidences))], dtype=float)


def reject_outliers(positions: np.ndarray, max_jump_per_frame: float) -> np.ndarray:
    """Drop points that jump further than `max_jump_per_frame * frames_since_last_good`.

    Walks forward from the first valid point; the allowed distance grows with the gap so the
    ball can reappear after being hidden for a while.
    """
    pos = np.array(positions, dtype=float, copy=True)
    last_idx: int | None = None
    for i in range(len(pos)):
        if np.isnan(pos[i]).any():
            continue
        if last_idx is None:
            last_idx = i
            continue
        gap = i - last_idx
        if np.linalg.norm(pos[i] - pos[last_idx]) > max_jump_per_frame * gap:
            pos[i] = np.nan
        else:
            last_idx = i
    return pos


def interpolate_gaps(positions: np.ndarray, max_gap: int) -> np.ndarray:
    """Linearly fill NaN runs of length <= `max_gap` that have valid points on both sides."""
    pos = np.array(positions, dtype=float, copy=True)
    valid = ~np.isnan(pos).any(axis=1)
    idx = np.flatnonzero(valid)
    for a, b in zip(idx[:-1], idx[1:], strict=True):
        gap = b - a - 1
        if 0 < gap <= max_gap:
            t = np.arange(1, gap + 1)[:, None] / (gap + 1)
            pos[a + 1 : b] = pos[a] + t * (pos[b] - pos[a])
    return pos


def clean_ball_track(positions: np.ndarray, max_jump_per_frame: float, max_gap: int) -> np.ndarray:
    """Outlier rejection followed by gap interpolation."""
    return interpolate_gaps(reject_outliers(positions, max_jump_per_frame), max_gap)


# ----------------------------------------------------------------------------- Kalman (Phase 5.5)


def kalman_smooth(
    positions: np.ndarray,
    dt: float,
    process_noise: float,
    measurement_noise: float,
    gate_sigma: float,
    max_gap: int,
    reinit_after: int = 3,
    reinit_max_step: float = float("inf"),
) -> tuple[np.ndarray, np.ndarray]:
    """Constant-velocity Kalman filter + RTS smoother for the ball.

    - Measurements further than `gate_sigma` (Mahalanobis) from the prediction are outliers.
    - If `reinit_after` consecutive rejected measurements agree with each other (each step
      <= `reinit_max_step` per frame), the filter was wrong (long kick, camera cut): it restarts
      from them, back-fills them, and the smoother does not blend across the restart.
    - Gaps (missing or rejected) of <= `max_gap` frames are filled by the motion model
      (a ball in flight keeps its velocity), longer gaps and the edges stay NaN.
    Returns (positions (N, 2), velocities (N, 2) per second); NaN where unknown.
    """
    z = np.asarray(positions, dtype=float).reshape(-1, 2)
    n = len(z)
    out_p = np.full((n, 2), np.nan)
    out_v = np.full((n, 2), np.nan)
    valid = ~np.isnan(z).any(axis=1)
    if n == 0 or not valid.any():
        return out_p, out_v

    F = np.eye(4)  # noqa: N806
    F[0, 2] = F[1, 3] = dt
    Hm = np.zeros((2, 4))  # noqa: N806
    Hm[0, 0] = Hm[1, 1] = 1.0
    Q = process_noise * np.diag([dt**4 / 4, dt**4 / 4, dt**2, dt**2])  # noqa: N806
    R = measurement_noise * np.eye(2)  # noqa: N806

    first = int(np.argmax(valid))
    x = np.array([z[first, 0], z[first, 1], 0.0, 0.0])
    P = np.diag([measurement_noise, measurement_noise, 1e4, 1e4])  # noqa: N806
    xs_f = np.zeros((n, 4))
    Ps_f = np.zeros((n, 4, 4))  # noqa: N806
    xs_p = np.zeros((n, 4))
    Ps_p = np.zeros((n, 4, 4))  # noqa: N806
    used = np.zeros(n, dtype=bool)
    restart = np.zeros(n, dtype=bool)  # smoother must not blend from k into k-1
    pending: list[int] = []  # consecutive rejected measurements that agree with each other
    P0 = np.diag([measurement_noise, measurement_noise, 1e4, 1e4])  # noqa: N806
    for k in range(first, n):
        if k > first:
            x = F @ x
            P = F @ P @ F.T + Q  # noqa: N806
        xs_p[k], Ps_p[k] = x, P
        if valid[k]:
            y = z[k] - Hm @ x
            S = Hm @ P @ Hm.T + R  # noqa: N806
            if k == first or float(y @ np.linalg.solve(S, y)) <= gate_sigma**2:
                K = P @ Hm.T @ np.linalg.inv(S)  # noqa: N806
                x = x + K @ y
                P = (np.eye(4) - K @ Hm) @ P  # noqa: N806
                used[k] = True
                pending = []
            else:
                if pending and (
                    np.linalg.norm(z[k] - z[pending[-1]]) > reinit_max_step * (k - pending[-1])
                ):
                    pending = []  # rejected points disagree: keep waiting
                pending.append(k)
                if len(pending) >= reinit_after:
                    # restart from the agreeing measurements and back-fill them
                    a, b = pending[0], pending[-1]
                    v = (z[b] - z[a]) / ((b - a) * dt) if b > a else np.zeros(2)
                    for j in pending:
                        xs_f[j] = np.array([*z[j], *v])
                        Ps_f[j] = P0.copy()
                        xs_p[j], Ps_p[j] = xs_f[j], P0.copy()
                        used[j] = True
                    restart[a] = True
                    x, P = np.array([*z[k], *v]), P0.copy()  # noqa: N806
                    pending = []
        xs_f[k], Ps_f[k] = x, P

    last = int(n - 1 - np.argmax(used[::-1]))
    xs = xs_f.copy()
    for k in range(last - 1, first - 1, -1):  # RTS backward pass
        if restart[k + 1]:
            continue  # do not blend across a restart
        C = Ps_f[k] @ F.T @ np.linalg.inv(Ps_p[k + 1])  # noqa: N806
        xs[k] = xs_f[k] + C @ (xs[k + 1] - xs_p[k + 1])

    # keep only points within max_gap of an accepted measurement on both sides
    idx = np.flatnonzero(used)
    keep = np.zeros(n, dtype=bool)
    keep[idx] = True
    for a, b in zip(idx[:-1], idx[1:], strict=True):
        if b - a - 1 <= max_gap:
            keep[a:b] = True
    out_p[keep] = xs[keep, :2]
    out_v[keep] = xs[keep, 2:]
    return out_p, out_v
