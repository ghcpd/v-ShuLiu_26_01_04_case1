#!/usr/bin/env bash
set -euo pipefail
python -m venv .venv-test
. .venv-test/bin/activate
pip install -q --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt
pytest -q --maxfail=1
