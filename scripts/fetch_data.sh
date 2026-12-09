#!/usr/bin/env bash
# Download and unpack the competition data into data/ (read-only afterwards).
# Needs a Kaggle API token: either the environment's network secret for
# api.kaggle.com (the CLI then needs any placeholder in KAGGLE_API_TOKEN),
# or KAGGLE_API_TOKEN / ~/.kaggle/kaggle.json on a local machine.
set -euo pipefail
cd "$(dirname "$0")/.."
pip install -q "kaggle>=2.2"
mkdir -p data
kaggle competitions download -c generalist-gaming-agent -p data
cd data && unzip -q -o generalist-gaming-agent.zip && rm generalist-gaming-agent.zip
chmod -R a-w . || true
ls -la
