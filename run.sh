#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
uv run --frozen --no-progress pytest -q
