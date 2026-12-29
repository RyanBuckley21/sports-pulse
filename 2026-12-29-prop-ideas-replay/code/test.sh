#!/bin/bash
# Everything on MADE-UP seasons, the two seasons side by side. bash test.sh PLAYER-LOGS.js
set -euo pipefail; cd "$(dirname "$0")"; W=$(mktemp -d); L=$1
one() { python3 -I synth.py $W/$1.parquet $1 $1 && python3 -I convert.py $W/$1.parquet $1 $W/$1.json && node pick.js $L $W/$1.json $W/$1.jsonl && python3 -I recount.py $W/$1.json $W/$1.jsonl; }
one 2024 & A=$!; one 2025 & B=$!; wait $A; wait $B
mkdir $W/out
python3 -I grade.py $W/out $W/2024.json $W/2024.jsonl $W/2025.json $W/2025.jsonl > $W/screen.txt & A=$!
node test.js $L $W/2024.json & B=$!
python3 -I test_grade.py $W & C=$!
wait $A; wait $B; wait $C; tail -8 $W/screen.txt; rm -rf $W; echo ALL PASSED
