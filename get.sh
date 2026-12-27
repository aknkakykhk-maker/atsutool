#!/bin/bash
# 最後の検査の結果を待って取ってくる
R=repos/aknkakykhk-maker/atsutool; W=${1:-540}; S=$(cd /root/ck && git rev-parse HEAD)
t=0; while :; do L=$(gh api "$R/actions/runs?branch=claude/atsutool-check-20261227&per_page=5" --jq ".workflow_runs[]|select(.head_sha==\"$S\")|\"\(.id) \(.status) \(.conclusion)\"" | head -1); set -- $L; [ "$2" = completed ] && break; sleep 8; t=$((t+8)); [ $t -ge $W ] && { echo "まだ $L"; exit 2; }; done
echo "$L"; A=$(gh api "$R/actions/runs/$1/artifacts" --jq '.artifacts[0].id'); rm -rf /root/ck_out/$1; mkdir -p /root/ck_out/$1; gh api "$R/actions/artifacts/$A/zip" > /root/ck_out/$1/o.zip && cd /root/ck_out/$1 && unzip -q o.zip && rm o.zip; ln -sfn /root/ck_out/$1 /root/ck_out/last; ls -la | head -40; tail -40 log.txt
[ "$3" != success ] && gh api "$R/actions/runs/$1/jobs" --jq '.jobs[]|.steps[]|select(.conclusion!="success")|.name+" "+.conclusion'
