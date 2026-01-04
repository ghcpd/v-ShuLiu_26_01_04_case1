#!/bin/bash

set -e

echo "=== Team Reminder Service Test Suite ==="
echo ""

# Check if we're in the right directory
if [ ! -f "requirements-dev.txt" ]; then
    echo "Error: requirements-dev.txt not found. Please run this script from the project root."
    exit 1
fi

# Set up Python environment
echo "Setting up Python environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements-dev.txt

# Run tests with coverage
echo ""
echo "Running tests with coverage..."
pytest tests/ -v --cov=app --cov-report=term-missing --cov-report=html

# Print coverage summary
echo ""
echo "=== Test Summary ==="
pytest tests/ --cov=app --cov-report=term-missing:skip-covered -q

echo ""
echo "All tests passed!"
