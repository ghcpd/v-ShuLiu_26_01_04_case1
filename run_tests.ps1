# Team Reminder Service Test Suite (PowerShell)

$ErrorActionPreference = "Stop"

Write-Host "=== Team Reminder Service Test Suite ===" -ForegroundColor Cyan
Write-Host ""

# Check if we're in the right directory
if (-not (Test-Path "requirements-dev.txt")) {
    Write-Host "Error: requirements-dev.txt not found. Please run this script from the project root." -ForegroundColor Red
    exit 1
}

# Set up Python environment
Write-Host "Setting up Python environment..." -ForegroundColor Yellow
if (-not (Test-Path "venv")) {
    python -m venv venv
}

# Activate virtual environment
& ".\venv\Scripts\Activate.ps1"

# Install dependencies
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -q -r requirements-dev.txt

# Run tests with coverage
Write-Host ""
Write-Host "Running tests with coverage..." -ForegroundColor Yellow
pytest tests/ -v --cov=app --cov-report=term-missing --cov-report=html

# Print coverage summary
Write-Host ""
Write-Host "=== Test Summary ===" -ForegroundColor Cyan
pytest tests/ --cov=app --cov-report=term-missing:skip-covered -q

Write-Host ""
Write-Host "All tests passed!" -ForegroundColor Green
