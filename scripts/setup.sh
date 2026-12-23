#!/usr/bin/env bash
# Create the private Python environment for reader_load.py.
# Usage: bash scripts/setup.sh          (small model, about 50 MB)
#        bash scripts/setup.sh --trf    (also the transformer model, about 1.5 GB more)
set -euo pipefail
cd "$(dirname "$0")/.."

# Keep an environment that is already there, so that you can run this script
# again after a failed download.
[[ -x .venv/bin/python ]] || uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python spacy wordfreq
uv pip install --python .venv/bin/python "$(.venv/bin/python -m spacy info en_core_web_sm --url)"

if [[ "${1:-}" == "--trf" ]]; then
  uv pip install --python .venv/bin/python spacy-transformers
  uv pip install --python .venv/bin/python "$(.venv/bin/python -m spacy info en_core_web_trf --url)"
fi

.venv/bin/python -m spacy validate
.venv/bin/python scripts/reader_load.py --selftest
