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

### Status
- 0a: done for this container. No GPU here, so 0e (VLM latency) is blocked until a GPU is chosen.
- 0b–0d: blocked on a Kaggle API token. `scripts/fetch_data.sh` is ready to run once it exists.
- Stub and random agents written in `agents/` but UNVERIFIED against `gga/protocol.py`.

### GPU options (decision pending from owner)
- Kaggle GPU quota: free, limited weekly hours; the scored runtime has an RTX Pro 6000 (96 GB).
- Rented GPU with ≥48 GB: roughly $1–3/hour depending on provider and card.

### Open questions
See RESEARCH.md; all six are unanswered until the data is downloaded.
