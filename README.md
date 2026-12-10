# Generalist Gaming Agent

Work toward the Kaggle code competition
[Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent).

- `RESEARCH.md`: Phase 0 findings about the harness, starters, timing and models
- `NOTES.md`: decisions and environment notes
- `MODELS.md`: every model and dataset used, with license
- `agents/`: baseline agents (idle, random, slow probe)
- `scripts/phase0_baselines.sh`: runs the baselines on the 4 sample games locally
- `kaggle/phase0_gpu/`: private Kaggle notebook (RTX Pro 6000): render speed and VLM latency

Setup (dev container): download the data into `data/` with
`kaggle competitions download -c generalist-gaming-agent`, unzip, `chmod +x` the files under
`data/kit/browsers`, create `.venv` and `pip install --no-index --find-links data/kit/wheels playwright==1.60.0`
plus `pillow fastapi uvicorn numpy`. Competition data is never committed.
