#!/bin/bash
mkdir -p out
(cd base && python3 -m http.server 8001 --bind 127.0.0.1 >/dev/null 2>&1 &)
(cd app && python3 -m http.server 8000 --bind 127.0.0.1 >/dev/null 2>&1 &)
sleep 2
python3 -u shot.py 2>&1 | tee out/log.txt
