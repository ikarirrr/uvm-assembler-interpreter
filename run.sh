#!/usr/bin/env bash
# Automated checks, valid from the project root or any other directory.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m unittest discover -s tests -v
