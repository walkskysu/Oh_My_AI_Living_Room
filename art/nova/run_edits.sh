#!/bin/bash
# Pose edits used: see the prompts in workflows/edit_<pose>.json node 459 (built with make_edit.py from omalr_nova_white.png).
cd "$(dirname "$0")"
for p in "$@"; do
  curl -s -X POST http://127.0.0.1:8188/free -H "Content-Type: application/json" -d "{\"unload_models\":true,\"free_memory\":true}" > /dev/null
  ~/.venvs/comfy-mcp/bin/comfy --json run --workflow workflows/edit_$p.json --host 127.0.0.1 --port 8188 --wait --timeout 1200 > gen/_run_$p.json 2>&1
  echo "$p done: $(tail -c 300 gen/_run_$p.json)"
done
