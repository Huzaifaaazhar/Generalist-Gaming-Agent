# NOTES

Running log of decisions, measurements and open questions.

## 2026-12-10 — Phase 0

### Decisions
- **Everything on Kaggle, free.** The owner supplied a Kaggle API token (stored only in `~/.kaggle/access_token`
  in the dev container, never in the repo). The dev container downloads data and pushes **private** notebooks;
  GPU work runs on Kaggle's free quota. No competition submission without the owner's go-ahead.
- Competition data lives in `data/` (gitignored, never committed). Public notebooks we read live in `refs/`
  (gitignored).
- Local harness runs use a venv (`.venv/`) with the dataset's own Playwright 1.60.0 wheel and its bundled
  Chromium 148 (`PLAYWRIGHT_BROWSERS_PATH=data/kit/browsers`). The browser files lose their execute bit when the
  zip is unpacked: `chmod +x` them (the starters do the same on Kaggle).

### Dev container
| Check | Result |
| --- | --- |
| GPU | none |
| CPUs / disk | 4 / about 60 GB free |
| Python | 3.13.18 (matches the kit's cp313 greenlet wheel) |
| WebGL | SwiftShader (software): WebGL games render below real time here |

### Kaggle
- Username `huzaifaazhar05`; entered the competition.
- Notebooks can request machine shape `NvidiaRtxPro6000` through the API (both starters use it).
- Phase 0 GPU notebook: `huzaifaazhar05/gga-phase0-gpu` (private), source in `kaggle/phase0_gpu/`.

### Status
See RESEARCH.md for answers and measurements.

## 2026-12-10 — Phases 1-2

### Decisions
- Practice games score themselves through the same reader hook the competition uses, so local and Kaggle
  runs give real normalized scores. Three splits: train (develop), held-out (check generality), edge
  (assumptions broken on purpose). The agent never reads a game id or title.
- Agent = fast layer (replies in ~10-30 ms) + background planner. The game never waits (Phase 0: a 3 s
  reply costs 64 frames), so the model never sits on the step path.
- Planner model: Qwen3-VL 8B Instruct (Apache 2.0), plain transformers, one process on the GPU.

### Bugs found by running things
- Suite eval on Kaggle: eval.py did not see the suite root env; the runner refuses GGA_SEED with --salt.
- Planner replies were 97% unusable: the model writes one op without the outer list. Found with
  Qwen3-VL 2B on CPU; parser fixed.
- Plans were then all discarded as stale: replies took ~3.7 s and the agent dropped anything over 3 s.
- The harness hides page overflow, so page-level scrolling never reveals content.
- Minimize games need a "min" reader and no placeholder value before a result exists.

### Kaggle
- Private kernels: gga-phase0-gpu, gga-suite-eval, gga-generalist-agent (submission notebook, dry run
  passed: setup 20 s, agent loaded by the inference server, placeholder written). No competition
  submission has been made.
- At most 2 batch GPU sessions at a time.
