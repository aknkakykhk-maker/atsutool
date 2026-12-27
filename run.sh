#!/bin/bash
mkdir -p out
(cd base && python3 -m http.server 8001 --bind 127.0.0.1 >/dev/null 2>&1 &)
(cd app && python3 -m http.server 8000 --bind 127.0.0.1 >/dev/null 2>&1 &)
sleep 2
for m in $(cat mode); do case $m in
 shot) python3 -u shot.py 2>&1 | tee out/log.txt;;
 tests:*) python3 -u alltests.py ${m#tests:} 2>&1 | tee out/tests_${m#tests:}.txt;;
esac; done
