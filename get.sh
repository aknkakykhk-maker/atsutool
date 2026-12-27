#!/bin/bash
# 最後の検査の結果を待って、記録から出力を取り出す
R=repos/aknkakykhk-maker/atsutool; W=${1:-60}; S=$(cd /root/ck && git rev-parse HEAD); t=0
while :; do L=$(gh api "$R/actions/runs?branch=claude/atsutool-check-20261227&per_page=5" --jq ".workflow_runs[]|select(.head_sha==\"$S\")|\"\(.id) \(.status) \(.conclusion)\"" | head -1); set -- $L; [ "$2" = completed ] && break; sleep 5; t=$((t+5)); [ $t -ge $W ] && { echo "まだ $L"; exit 2; }; done
echo "$L"; J=$(gh api $R/actions/runs/$1/jobs --jq '.jobs[0].id'); D=/root/ck_out/$1; mkdir -p $D; gh api $R/actions/jobs/$J/logs > $D.log
grep -oP 'Z PK:\K.*' $D.log | tr -d '\r\n' | base64 -d | tar xz -C $D; ln -sfn $D /root/ck_out/last
ls $D | head -60; [ -f $D/log.txt ] && tail -${2:-40} $D/log.txt; [ "$3" = success ] || gh api $R/actions/runs/$1/jobs --jq '.jobs[]|.steps[]|select(.conclusion=="failure")|.name' 
