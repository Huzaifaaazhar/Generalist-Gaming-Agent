# Generalist Gaming Agent

Work toward the Kaggle code competition
[Generalist Gaming Agent](https://www.kaggle.com/competitions/generalist-gaming-agent).

| Path | What it is |
| --- | --- |
| `agent/agent.py` | The submitted agent: a fast controller that never blocks (controls parsed from the brief, start-screen opener, object detection, explorer over macro actions) plus a background planner client |
| `agent/vlm_server.py` | Local planner server: a vision-language model (Qwen3-VL 8B on Kaggle) answers with short op lists on a 0-999 grid |
| `suite/`, `SUITE.md` | 42 self-scoring practice games: 16 train, 8 held-out, 18 edge cases |
| `eval.py` | Scores an agent on the suite through the real harness (`python eval.py --agent agent/agent.py --suite suite_edge`) |
| `scripts/make_suite_root.py` | Builds `suite_root/`: the dataset harness plus the practice games and their score readers |
| `kaggle/suite_eval/` | Kaggle GPU notebook: scores agents on the whole suite |
| `kaggle/submission/` | The competition notebook (`build_notebook.py` writes it) |
| `RESEARCH.md`, `RESULTS.md`, `NOTES.md`, `MODELS.md` | Findings, scores, decisions, models and licenses |

Setup (dev container): download the data into `data/` with
`kaggle competitions download -c generalist-gaming-agent`, unzip, `chmod +x` the files under
`data/kit/browsers`, create `.venv` and `pip install --no-index --find-links data/kit/wheels playwright==1.60.0`
plus `pillow numpy`, then `python scripts/make_suite_root.py`. Competition data is never committed.
Code for Kaggle runs is uploaded as the private dataset `huzaifaazhar05/gga-agent-code` by
`scripts/push_code_dataset.sh`.
