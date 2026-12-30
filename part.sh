#!/bin/bash
# 終わった分から結果を取る。part.sh 待つ秒
R=repos/aknkakykhk-maker/atsutool; S=$(cd /root/ck && git rev-parse HEAD); W=${1:-0}; t=0
ID=$(gh api "$R/actions/runs?branch=claude/atsutool-check2-20261231&per_page=5" --jq ".workflow_runs[]|select(.head_sha==\"$S\")|.id" | head -1); D=/root/ck_out/$ID; mkdir -p $D/.got; ln -sfn $D /root/ck_out/last
while :; do
 J=$(gh api "$R/actions/runs/$ID/jobs?per_page=60" --jq '.jobs[]|select(.name!="plan")|"\(.id) \(.status) \(.conclusion) \(.name)"'); N=0
 while read id st co nm; do if [ "$st" = completed ]; then [ -e $D/.got/$id ] || { touch $D/.got/$id; ( gh api $R/actions/jobs/$id/logs > $D/$id.log; grep -oP 'Z PK:\K.*' $D/$id.log | tr -d '\r\n' | base64 -d 2>/dev/null | tar xz -C $D 2>/dev/null; rm $D/$id.log; echo "取得 $nm $co" ) & }; else N=$((N+1)); fi; done <<< "$J"; wait
 [ $N = 0 ] && { echo 全部終わり; break; }; [ $t -ge $W ] && { echo "残り $N"; break; }; sleep 6; t=$((t+6)); done
