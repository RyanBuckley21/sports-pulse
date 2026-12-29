#!/bin/bash
# The one run. bash run.sh PLAYER-LOGS.js WORKDIR
set -euo pipefail; cd "$(dirname "$0")"; L=$1; W=$2; mkdir -p $W/out
export EXPLORER_SHA=af0d173dfbe2458b2bc908578a800b223a06a0572706026a98737197df644a7f
[ ! -e $W/READ_STARTED ] || { echo "already read once"; exit 1; }
U=https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores
one() { curl -sSfL --retry 3 -o $W/full_$1.parquet $U/player_box_$1.parquet; sha256sum $W/full_$1.parquet | sed "s#$W/##"; python3 -I convert.py $W/full_$1.parquet $1 $W/$1.json; rm -f $W/full_$1.parquet
        node pick.js $L $W/$1.json $W/$1.jsonl; python3 -I recount.py $W/$1.json $W/$1.jsonl; }
one 2024 > $W/s2024.txt & A=$!; one 2025 > $W/s2025.txt & B=$!; S=0; wait $A || S=1; wait $B || S=1; cat $W/s2024.txt $W/s2025.txt; [ $S = 0 ] || { echo "STOPPED before any result"; exit 1; }
(cd $W && sha256sum 2024.json 2025.json 2024.jsonl 2025.jsonl) | tee $W/out/inputs.sha256
cat $W/s2024.txt $W/s2025.txt > $W/out/stages.txt
date -u +%FT%TZ > $W/READ_STARTED; cp $W/READ_STARTED $W/out/read_started.txt
python3 -I grade.py $W/out $W/2024.json $W/2024.jsonl $W/2025.json $W/2025.jsonl
