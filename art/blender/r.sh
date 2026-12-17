#!/usr/bin/env bash
# Run a command (normally a Blender render) with at most 2 running machine-wide.
#   art/blender/r.sh .blender/bin/python art/blender/render.py --designs d.json --out o --threads 2 ...
L=/tmp/taste-render-locks; mkdir -p "$L"
while true; do
  for s in a b; do
    exec 9>"$L/$s"
    if flock -n 9; then exec "$@"; fi
  done
  sleep 2
done
