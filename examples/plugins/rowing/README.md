# Rowing machine stroke rate

Use a fixed side view of one rower on an indoor machine. Start with at least 15 seconds of continuous,
steady strokes. In a clone with ffmpeg and the project installed, run

```bash
export SVC_PLUGIN_PATH="$PWD/examples/plugins"
uv run sports-video-coach run row.mp4 --plugin rowing
```

The run measures the opening cadence and makes frame sheets, then exits with code 3 for the review.
The reviewer sees the rate and a link to `run/cadence/cadence.json`. The file includes the measured
interval in seconds. To get just that file in a folder of your choice, run

```bash
uv run sports-video-coach rowing:cadence row.mp4 --out measurements
```

## What it measures

The stage samples the first 30 seconds at most. It shrinks frames to 48 by 27 grayscale pixels and
subtracts overall brightness and the average background. It compares the sequence with delayed copies
to find a returning pose over a whole stroke. The first strong peak close to the best match wins,
so a second or third repetition does not normally double the estimated period.

The search covers 14 to 48 strokes/min with room for at least three cycles. A short clip, little motion
or a weak match can give `spm: null` with a reason. The repeat score measures image similarity.
Any repeating movement can dominate it, including a moving camera or another athlete. Check the sheets
before quoting a rate. The estimate describes only the opening interval.

## Test with synthetic footage

`uv run pytest examples/plugins/rowing` generates temporary clips of a seat moving along a rail.
The rate tests allow an absolute error of 1 stroke/min. They cover 18 at 25 fps, 24 at 30 fps and
36 at 24 fps. A stationary seat and a four-second sample at 20 strokes/min must give no estimate.
A separate test drives the CLI through to the review handoff. These checks establish performance
on synthetic motion only. Accuracy on real rowing footage is unmeasured.
