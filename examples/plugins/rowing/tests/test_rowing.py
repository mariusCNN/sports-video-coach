"""Tests for the rowing plugin. In a clone: `uv run pytest <this folder>`; after `uv tool install`:
`uv run --isolated --no-project --with pytest --with sports-video-coach@git+https://github.com/mariusCNN/sports-video-coach@v0.4.0 pytest <this folder>`
(the revision new-plugin was run from, so the tests see the core this plugin was written against)."""
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from sports_video_coach import cli, plugin

HERE = Path(__file__).resolve().parents[1]           # this plugin's folder
MODULE = "svc_plugin_" + HERE.name.replace("-", "_")  # folder plugins import under this name


@pytest.fixture
def found(monkeypatch):
    """The plugins with this one's parent folder on SVC_PLUGIN_PATH, loaded afresh."""
    monkeypatch.setenv("SVC_PLUGIN_PATH", str(HERE.parent))
    monkeypatch.delitem(sys.modules, MODULE, raising=False)
    yield plugin.plugins(refresh=True)
    monkeypatch.undo()
    plugin.plugins(refresh=True)


def test_it_loads_with_no_error(found):
    assert "rowing" in found and not plugin.errors()


def test_plugins_lists_it(found, capsys):
    cli.list_plugins(["--json"])
    rows = {p["name"]: p for p in json.loads(capsys.readouterr().out)["plugins"]}
    assert "rowing" in rows and "review-check" in rows["rowing"]["stages"]


def test_its_step_table(found):
    """The review needs both the measurement and the frame sheets."""
    names = [s.name for s in found["rowing"].kinds[0].step_table()]
    assert names.index("cadence") < names.index("frames") < names.index("review") < names.index("report") and names[-1] == "film"


def clip(path, spm, fps, duration):
    """An asymmetric horizontal stroke against a static rail, one return per cycle."""
    phase = f"2*PI*{spm}*t/60"
    graph = (f"color=0x303030:size=320x180:rate={fps},drawbox=x=30:y=120:w=260:h=4:color=gray:t=fill[rail];"
             f"color=white:size=40x60:rate={fps}[seat];"
             f"[rail][seat]overlay=x='140+95*sin({phase}+0.25*sin({phase}))':y=60")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", graph, "-t", str(duration),
                    "-pix_fmt", "yuv420p", str(path)], check=True)


@pytest.mark.parametrize("spm,fps,duration", [(18, 25, 18), (24, 30, 13), (36, 24, 16),
                                              (0, 25, 15), (20, 30, 4)])
def test_cadence(found, tmp_path, spm, fps, duration):
    """No estimate for a static image or too little evidence."""
    video = tmp_path / "seat.mp4"
    clip(video, spm, fps, duration)
    stage = importlib.import_module(MODULE + ".cadence")
    stage.main([str(video), "--out", str(tmp_path)])
    result = json.loads((tmp_path / "cadence.json").read_text(encoding="utf8"))
    if spm == 0 or duration == 4:
        assert result["spm"] is None and result["reason"]
    else:
        assert result["spm"] == pytest.approx(spm, abs=1)


def test_run_hands_opening_rate_to_review(tmp_path, monkeypatch):
    video = tmp_path / "row.mp4"
    clip(video, 24, 30, 13)
    workspace = tmp_path / "ws"
    monkeypatch.setenv("SVC_PLUGIN_PATH", str(HERE.parent))
    monkeypatch.setenv("SVC_WORKSPACE", str(workspace))
    run = subprocess.run(["sports-video-coach", "run", str(video), "--plugin", "rowing"],
                         cwd=tmp_path, capture_output=True, text=True)
    output = run.stdout + run.stderr
    assert run.returncode == 3, output
    assert "waiting for the agent: review" in output
    assert "Opening rate: 24.0 strokes/min" in output
    [folder] = (workspace / "analysis" / "rowing").iterdir()
    assert (folder / "run/frames/frames.json").exists()
    data = json.loads((folder / "run/cadence/cadence.json").read_text(encoding="utf8"))
    assert data["spm"] == 24 and data["seconds"] == 13
