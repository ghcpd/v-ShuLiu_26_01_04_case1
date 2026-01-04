# PowerShell test runner
Set-StrictMode -Version Latest
python -m pip install -r requirements.txt -q
python -m pip install -r requirements-dev.txt -q
pytest -q --disable-warnings
