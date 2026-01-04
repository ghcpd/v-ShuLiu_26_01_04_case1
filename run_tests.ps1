$ErrorActionPreference = 'Stop'
python -m venv .venv-test
. .\.venv-test\Scripts\Activate.ps1
python -m pip install -q --upgrade pip
python -m pip install -r requirements.txt -r requirements-dev.txt
pytest -q --maxfail=1
