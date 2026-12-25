"""Estimate opening strokes per minute from a steady, side-on rowing machine clip."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np

from sports_video_coach import media

MAX_SECONDS = 30
MIN_SPM, MAX_SPM = 14, 48
MIN_REPEAT = 0.65


def estimate(frames: np.ndarray, fps: float) -> dict:
    """Find the earliest strong repeat of the sequence of poses."""
    if len(frames) < 3 * 60 * fps / MAX_SPM:
        return {"spm": None, "reason": "too short for three strokes"}
    # Remove global brightness changes and the stationary background. The same
    # pose recurs every stroke, whereas motion magnitude can peak twice.
    x = frames.astype(np.float32)
    x -= x.mean(axis=(1, 2), keepdims=True)
    x -= x.mean(axis=0)
    if np.mean(x * x) < 4:  # less than two grey levels RMS
        return {"spm": None, "reason": "too little motion"}

    lo = math.floor(60 * fps / MAX_SPM)
    hi = min(math.ceil(60 * fps / MIN_SPM), len(x) // 3)
    scores = []
    for lag in range(lo - 1, hi + 2):
        a, b = x[:-lag], x[lag:]
        energy = np.sum(a * a) + np.sum(b * b)
        scores.append(float(2 * np.sum(a * b) / energy) if energy else 0.0)

    # Multiples of the stroke period repeat too. Prefer the earliest peak
    # near the best match, interpolating between frames for fractional periods.
    threshold = max(MIN_REPEAT, 0.9 * max(scores))
    for lag, (left, peak, right) in enumerate(zip(scores, scores[1:], scores[2:]), lo):
        if peak >= threshold and left < peak >= right:
            period = lag + 0.5 * (right - left) / (2 * peak - left - right)
            rate = round(60 * fps / period, 1)
            if MIN_SPM <= rate <= MAX_SPM:
                return {"spm": rate, "repeat_score": round(peak, 3)}
    return {"spm": None, "reason": "no steady repeat in the supported range"}


def measure(video: Path) -> dict:
    """Read at most 30 seconds and retain only small grayscale frames."""
    cap = cv2.VideoCapture(str(video))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not math.isfinite(fps) or fps < 5:
            raise ValueError("need a readable video at 5 fps or higher")
        stride = max(1, round(fps / 25))
        frames = []
        for i in range(round(MAX_SECONDS * fps)):
            if not cap.grab():
                break
            if i % stride == 0:
                ok, image = cap.retrieve()
                if not ok:
                    raise ValueError(f"could not decode frame {i}")
                small = cv2.resize(image, (48, 27), interpolation=cv2.INTER_AREA)
                frames.append(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
    finally:
        cap.release()
    if not frames:
        raise ValueError("no video frames decoded")
    result = estimate(np.asarray(frames), fps / stride)
    return dict(result, start_s=0, seconds=round(len(frames) * stride / fps, 2))


def main(argv=None):
    """Write cadence.json for the review step."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    result = measure(args.video)
    args.out.mkdir(parents=True, exist_ok=True)
    media.write_text_atomic(args.out / "cadence.json", json.dumps(result, indent=2) + "\n")
    print(result["reason"] if result["spm"] is None else f"{result['spm']} strokes/min")
