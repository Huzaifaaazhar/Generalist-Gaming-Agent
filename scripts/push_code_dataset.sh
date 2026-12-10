#!/usr/bin/env bash
# Upload agent + suite code as the private Kaggle dataset huzaifaazhar05/gga-agent-code (new version if it exists).
set -euo pipefail
cd "$(dirname "$0")/.."
D=$(mktemp -d)
mkdir -p "$D/code/scripts"
cp -r agent agents suite eval.py "$D/code/"
cp scripts/make_suite_root.py "$D/code/scripts/"
find "$D" -name __pycache__ -prune -exec rm -rf {} +
cat > "$D/dataset-metadata.json" <<J
{"title": "gga-agent-code", "id": "huzaifaazhar05/gga-agent-code", "licenses": [{"name": "CC0-1.0"}]}
J
if kaggle datasets status huzaifaazhar05/gga-agent-code >/dev/null 2>&1; then
  kaggle datasets version -p "$D" -m "${1:-update}" --dir-mode zip -q
else
  kaggle datasets create -p "$D" --dir-mode zip -q
fi
rm -rf "$D"
