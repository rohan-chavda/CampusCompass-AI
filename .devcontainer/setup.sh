#!/usr/bin/env bash
# Runs once when the codespace is created: install the Python and Next.js dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
python -m pip install --upgrade pip
python -m pip install -r python-api/requirements.txt
(cd campuscompass-nextjs && npm ci)
