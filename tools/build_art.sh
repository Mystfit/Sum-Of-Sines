#!/bin/sh
# Renders all pictures again where needed (build/cache keeps the slow parts).
cd "$(dirname "$0")/.." && for f in room world face; do .venv/bin/python tools/art/make_$f.py || exit 1; done
