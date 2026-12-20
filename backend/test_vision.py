import subprocess
import cv2
import numpy as np
import pipeline
from vision import track, analyze, select_frames


def test_scene_between_old_sample_times(tmp_path):
    clip = tmp_path / "cut.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=red:s=160x128:r=20:d=12",
            "-vf",
            "drawbox=color=blue:t=fill:enable='between(t,3.1,3.8)'",
            "-c:v",
            "libx264",
            str(clip),
        ],
        check=True,
    )
    selected = pipeline.frames(clip, tmp_path)
    times = [t for t, _ in selected]
    assert times == sorted(set(times)) and len(times) <= 6
    assert any(
        3.1 <= t <= 3.8 and cv2.imread(str(path))[30, 30, 0] > 200
        for t, path in selected
    )
    assert any(3.8 < t < 4.5 for t in times)


def test_track_local_motion_and_pan():
    rng = np.random.default_rng(42)
    patch = rng.integers(0, 256, (38, 38), dtype=np.uint8)
    a = np.zeros((135, 240), np.uint8)
    b = a.copy()
    a[48:86, 50:88] = patch
    b[48:86, 58:96] = patch
    assert 7 < track(a, b) < 9
    background = rng.integers(0, 256, a.shape, dtype=np.uint8)
    assert track(background, np.roll(background, 5, axis=1)) < 1


def test_rank_motion_and_suppress_duplicates(tmp_path):
    samples = []
    patch = np.random.default_rng(7).integers(0, 256, (38, 38, 3), dtype=np.uint8)
    for i in range(49):
        frame = np.zeros((135, 240, 3), np.uint8)
        x = 40 + min(4, max(0, i - 10)) * 8
        frame[48:86, x : x + 38] = patch
        path = tmp_path / f"{i}.jpg"
        assert cv2.imwrite(str(path), frame)
        samples.append((i / 4, path))
    measured = list(analyze(samples, []))
    assert not any(c.cut for c in measured)
    assert measured[12].motion > 0.6
    selected = select_frames(samples)
    assert any(2.5 < t <= 3.5 for t, _ in selected)
    assert len(selected) < 7


def test_rapid_cuts_capped(tmp_path):
    paths = [tmp_path / f"{n}.jpg" for n in (0, 1)]
    for index, path in enumerate(paths):
        assert cv2.imwrite(str(path), np.full((96, 144, 3), index * 255, np.uint8))
    samples = [(i / 4, paths[i % 2]) for i in range(1200)]
    picks = select_frames(samples)
    assert len(picks) == 150
    assert picks[0][0] == 0 and picks[-1][0] > 299
