#!/bin/bash

# Install runtime dependencies
pip install -r requirements.txt

# Install dev dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/ -v

# Print basic metrics
echo "Tests completed. Check output above for results."