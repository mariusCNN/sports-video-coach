"""Rowing machine cadence and film review for a fixed side view."""
from __future__ import annotations

from pathlib import Path

from sports_video_coach.plugin import Kind, Plugin

NAME = "rowing"
SPORT = "rowing"

PLUGIN = Plugin(
    name=NAME,
    summary="Measure steady rowing cadence from a stationary side view, then review the frames",
    use_when="one rowing machine, fixed side camera, continuous strokes at the start",
    stages={
        "cadence": (f"{__name__}.cadence", "measure opening strokes per minute in run/cadence/cadence.json"),
        "new": (f"{__name__}.new", "start an analysis from one or more videos: analysis.json naming the video where "
                                  "it is (several: joined into the folder's video.mp4)"),
        "review-check": (f"{__name__}.unit", "check run/review/review.json against the review brief"),
    },
    kinds=[Kind("analysis", "analysis.json", f"{__name__}.unit:Analysis", f"{__name__}.unit:STEPS",
                match=lambda d: d.get("plugin", NAME) == NAME)],
    prompts=Path(__file__).parent / "prompts",
)
