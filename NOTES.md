# NOTES

Running log of decisions, measurements and open questions.

## 2026-12-09 — Phase 0 start

### Environment (cloud dev container)
| Check | Result | Command |
| --- | --- | --- |
| GPU | none (`nvidia-smi` not installed) | `nvidia-smi` |
| Python | 3.13.18 | `python3 --version` |
| Disk | 60 GB free of 252 GB | `df -h .` |
| Kaggle CLI | 2.2.5 installed | `pip install kaggle; kaggle --version` |
| Network | `www.kaggle.com` and `storage.googleapis.com` reachable | `curl -w "%{http_code}"` |
| Kaggle auth | not configured | `ls ~/.kaggle`, `env` |

Kaggle CLI 2.x sends `Authorization: Bearer <KAGGLE_API_TOKEN>` to `https://api.kaggle.com/v1/...`
(see `kagglesdk/kaggle_http_client.py`).

### Decision: everything runs free on Kaggle
No Kaggle API token and no paid hardware. All data access, baseline runs and GPU work happen
inside Kaggle notebooks; results come back as a zip the owner attaches to the chat.
The dev container is only for writing code and notebooks.

### Status
- 0a: dev container checked (above). Kaggle's GPU is measured by the notebook.
- 0b–0e: packed into `notebooks/phase0_recon.ipynb` (built by `scripts/build_phase0_notebook.py`).
  Tested end to end here against a fake harness (fake `gga/` package, 3 s games): all parts run,
  the report zip is produced, and the no-GPU path skips Part 5 cleanly. Not yet run on Kaggle.

### Open questions
See RESEARCH.md; all six are unanswered until the data is downloaded.
