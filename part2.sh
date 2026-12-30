#!/bin/bash
# part.sh と同じ。1回の取得を短く区切る
R=repos/aknkakykhk-maker/atsutool; S=$(cd /root/ck && git rev-parse HEAD)
ID=$(gh api "$R/actions/runs?branch=claude/atsutool-check2-20261231&per_page=5" --jq ".workflow_runs[]|select(.head_sha==\"$S\")|.id" | head -1); D=/root/ck_out/$ID; mkdir -p $D/.got; ln -sfn $D /root/ck_out/last
gh api "$R/actions/runs/$ID/jobs?per_page=60" --jq '.jobs[]|select(.name!="plan")|"\(.id) \(.status) \(.conclusion) \(.name)"' > /tmp/jobs
while read id st co nm; do [ "$st" = completed ] && [ ! -e $D/.got/$id ] && { if timeout 25 gh api $R/actions/jobs/$id/logs > $D/$id.log; then grep -oP 'Z PK:\K.*' $D/$id.log | tr -d '\r\n' | base64 -d 2>/dev/null | tar xz -C $D 2>/dev/null; rm $D/$id.log; touch $D/.got/$id; echo "取得 $nm $co"; fi; } & done < /tmp/jobs; wait
echo "残り $(grep -vc completed /tmp/jobs)"
