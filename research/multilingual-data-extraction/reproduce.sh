#!/usr/bin/env bash
# Run exclusively on a local CPU. No API keys or GPU rentals.
# Usage: bash research/multilingual-data-extraction/reproduce.sh /path/to/llama-server /path/to/gguf-dir /tmp/serum-reproduced
set -euo pipefail
BIN=${1:?path to llama-server b13849}
MODELS=${2:?directory containing pinned GGUF downloads}
OUT=${3:?new output directory}
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
pid=
trap 'if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi' EXIT
for segment in first remaining strong; do
  case "$segment" in
    first) names="smol135 smol360 0.5"; ordinals="7,8,11"; suffix="" ;;
    remaining) names="smol135 smol360 0.5"; ordinals="3,5,6,12"; suffix="-more" ;;
    strong) names="1.5"; ordinals="3,5,6,7,8,11,12"; suffix="" ;;
  esac
  for n in $names; do
  META="$HERE/results/model-$n.json"
  F=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["files"][0])' "$META")
  HASH=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$META")
  echo "$HASH  $MODELS/$F" | sha256sum --check -
  "$BIN" -m "$MODELS/$F" --alias "$n" --host 127.0.0.1 --port 8777 -ngl 0 -t 2 -tb 2 -c 2048 -np 1 --seed 42 >"$OUT/server-$n$suffix.log" 2>&1 &
  pid=$!
  for try in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:8777/health >/dev/null 2>&1; then break; fi
    if ! kill -0 "$pid" 2>/dev/null; then tail -40 "$OUT/server-$n$suffix.log"; exit 1; fi
    sleep 2
  done
  curl -fsS http://127.0.0.1:8777/health >/dev/null
  python3 "$HERE/run.py" --model "$n" --metadata "$META" --out "$OUT/$n$suffix.jsonl" --workers 1 --ordinals "$ordinals" --max-tokens 128
  kill "$pid"; wait "$pid" || true; pid=
  done
done
python3 "$HERE/summarize.py" --directory "$OUT" --ordinals 3,5,6,7,8,11,12 > "$OUT/summary.json"
