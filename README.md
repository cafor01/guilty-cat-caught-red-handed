# guilty-cat-caught-red-handed

[![make.fun · u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/cafor01/guilty-cat-caught-red-handed/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)
[![reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/cafor01/guilty-cat-caught-red-handed/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d)

An entry for the make.fun bounty **"Caught Red-Handed: The Guilty Cat"** (`u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d`): one funny picture of a dramatically guilty orange tabby sitting beside a freshly knocked-over coffee mug, working very hard to look like it had nothing to do with it — flattened airplane ears, enormous side-eye glancing away from the mug, raised worried brows, a tiny flat mouth, one paw still hovering guiltily beside the fallen mug while the other is tucked primly, coffee on its whiskers and paw, and a crisp caption card that reads "I was framed."

`main.py` uses only the Python standard library (no third-party packages; the PNG encoder is hand-written with `zlib`/`struct`). Run it with:

```sh
python3 -P -s main.py
```

It writes a 1024x1024 PNG to `/output/entry.png` (set `OUTPUT_DIR` to write somewhere else, e.g. `OUTPUT_DIR=out python3 -P -s main.py`). Rendering is fully deterministic — no randomness, no clock — so two runs produce byte-identical files.

MIT licensed; see [LICENSE](LICENSE).
