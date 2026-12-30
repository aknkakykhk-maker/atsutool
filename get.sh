#!/bin/bash
# 最後の検査の結果を待って、記録から出力を取り出す
R=repos/aknkakykhk-maker/atsutool; W=${1:-60}; S=$(cd /root/ck && git rev-parse HEAD); t=0
while :; do L=$(gh api "$R/actions/runs?branch=claude/atsutool-check2-20261231&per_page=5" --jq ".workflow_runs[]|select(.head_sha==\"$S\")|\"\(.id) \(.status) \(.conclusion)\"" | head -1); set -- $L; [ "$2" = completed ] && break; sleep 5; t=$((t+5)); [ $t -ge $W ] && { echo "まだ $L"; exit 2; }; done
echo "$L"; D=/root/ck_out/$1; mkdir -p $D
for J in $(gh api "$R/actions/runs/$1/jobs?per_page=50" --jq '.jobs[]|select(.name!="plan")|.id'); do ( gh api $R/actions/jobs/$J/logs > $D/$J.log; grep -oP 'Z PK:\K.*' $D/$J.log | tr -d '\r\n' | base64 -d 2>/dev/null | tar xz -C $D 2>/dev/null; rm $D/$J.log ) & done; wait
ln -sfn $D /root/ck_out/last; ls $D | tr '\n' ' '; echo; tail -n 90 $D/*.txt
