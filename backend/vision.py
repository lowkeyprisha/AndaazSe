"""Select time-grounded cooking evidence locally, before sending images to Bedrock."""

from dataclasses import dataclass
from pathlib import Path
import math

import cv2
import numpy as np


@dataclass
class Candidate:
    time: float
    path: Path
    thumbnail: np.ndarray
    cut: bool
    motion: float
    clarity: float
    spoken: bool

    @property
    def score(self):
        return 2 * self.motion + self.clarity + 0.45 * self.spoken


def track(previous, current):
    """Measure local corner motion in pixels after subtracting camera translation."""
    points = cv2.goodFeaturesToTrack(previous, 120, 0.015, 5)
    if points is None or len(points) < 3:
        return 0.0
    options = dict(winSize=(19, 19), maxLevel=3)
    moved, ok, _ = cv2.calcOpticalFlowPyrLK(previous, current, points, None, **options)
    back, found, _ = cv2.calcOpticalFlowPyrLK(current, previous, moved, None, **options)
    start = points.reshape(-1, 2)
    error = np.linalg.norm(back.reshape(-1, 2) - start, axis=1)
    valid = (ok.ravel() == 1) & (found.ravel() == 1) & (error < 1.5)
    if valid.sum() < 3:
        return 0.0
    delta = moved.reshape(-1, 2)[valid] - start[valid]
    # Only infer camera motion from tracks distributed across the image.
    spread = np.ptp(start[valid], axis=0)
    if len(delta) >= 8 and np.all(spread > np.array(previous.shape[::-1]) * 0.4):
        delta -= np.median(delta, axis=0)
    lengths = np.linalg.norm(delta, axis=1)
    return float(np.median(np.sort(lengths)[-max(3, len(lengths) // 8) :]))


def analyze(samples, speech):
    previous = histogram = color = None
    for t, path in samples:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Unreadable video frame")
        h, w = image.shape[:2]
        ratio = 240 / max(w, h)
        small = cv2.resize(
            image,
            (max(1, round(w * ratio)), max(1, round(h * ratio))),
            interpolation=cv2.INTER_AREA,
        )
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        thumb = cv2.resize(small, (48, 32), interpolation=cv2.INTER_AREA)
        hist = cv2.calcHist([small], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3)
        hist = cv2.normalize(hist, None, alpha=1, norm_type=cv2.NORM_L1)
        clarity = min(1.0, math.log1p(cv2.Laplacian(gray, cv2.CV_32F).var()) / 7)
        cut, motion = False, 0.0
        if previous is not None:
            diff = cv2.absdiff(thumb, color)
            distance = cv2.compareHist(hist, histogram, cv2.HISTCMP_BHATTACHARYYA)
            cut = bool(distance > 0.48 and diff.mean() > 20)
            if not cut and diff.max() > 6:
                # Low-texture liquids may lack corners. Local change provides a fallback.
                changed = np.mean(diff.max(axis=2) > 22)
                motion = max(
                    min(track(previous, gray) / 10, 1.0), min(float(changed) * 3, 0.45)
                )
        spoken = any(s["start"] - 0.5 <= t <= s["end"] + 0.5 for s in speech)
        yield Candidate(t, path, thumb, cut, motion, clarity, spoken)
        previous, histogram, color = gray, hist, thumb


def select_frames(samples, speech=()):
    candidates = list(analyze(samples, speech))
    if not candidates:
        raise ValueError("No frames to analyze")
    # Bound inference to the old sampling budget, even for very fast edits.
    budget = min(150, int(candidates[-1].time / 2) + 1)
    selected = {0}
    boundaries = [i for i, c in enumerate(candidates) if c.cut]
    # Prefer distinct scenes. Spread picks over the whole clip if oversubscribed.
    if len(boundaries) > budget - 1:
        boundaries = [
            boundaries[i]
            for i in np.linspace(0, len(boundaries) - 1, budget - 1, dtype=int)
        ]
    for i in boundaries:
        window = [i]
        for j in range(i + 1, min(i + 3, len(candidates))):
            if candidates[j].cut or candidates[j].time - candidates[i].time > 0.55:
                break
            window.append(j)
        selected.add(max(window, key=lambda j: candidates[j].clarity))

    def add(i, gap, allow_static=False):
        if len(selected) >= budget or i in selected:
            return
        c = candidates[i]
        for j in selected:
            other = candidates[j]
            dt = abs(c.time - other.time)
            if dt < gap:
                return
            if not allow_static and dt < 8:
                diff = cv2.absdiff(c.thumbnail, other.thumbnail)
                if diff.mean() < 2 and np.mean(diff.max(axis=2) > 18) < 0.01:
                    return
        selected.add(i)

    # Anchor the end and cover quiet sections even if there is no speech or motion.
    add(len(candidates) - 1, 1.0, True)
    windows = {}
    for i, c in enumerate(candidates):
        windows.setdefault(int(c.time // 8), []).append(i)
    for group in windows.values():
        if selected.isdisjoint(group):
            add(max(group, key=lambda i: candidates[i].score), 1.0, True)
    for i in sorted(range(len(candidates)), key=lambda i: -candidates[i].score):
        if len(selected) == budget:
            break
        add(i, 0.75)
    return [(candidates[i].time, candidates[i].path) for i in sorted(selected)]
