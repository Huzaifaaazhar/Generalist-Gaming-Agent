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
