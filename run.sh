#!/bin/bash
mkdir -p out
(cd base && python3 -m http.server 8001 --bind 127.0.0.1 >/dev/null 2>&1 &)
(cd app && python3 -m http.server 8000 --bind 127.0.0.1 >/dev/null 2>&1 &)
sleep 2
grep -m1 'model name' /proc/cpuinfo
m=$1; case $m in
 tribeold) python3 app/tools/aisho.py 2026-12-27; (cd app && python3 -u tests/tribe_list.py --engine webkit --width 390 --out ../out/old; python3 -u tests/tribe_free.py --engine webkit --width 390 --out ../out/old) 2>&1 | tail -30 | tee out/tribeold.txt;;
 gstep) python3 -u gstep.py 2>&1 | tee out/gstep.txt;;
 homez) python3 -u homez.py 2>&1 | tee out/homez.txt;;
 homes) python3 -u homes.py 2>&1 | tee out/homes.txt;;
 shot) python3 -u shot.py 2>&1 | tee out/log.txt;;
 t:*) python3 -u alltests.py ${m#t:} 2>&1 | tee "out/$(echo $m | tr :/ __).txt";;
 tour:*) python3 -u tour.py $(echo ${m#tour:} | tr "," " ") 2>&1 | tee "out/$(echo $m | tr :/ __).txt";;
 film2) python3 -u film2.py 2>&1 | tee out/film2.txt;;
 film3) python3 -u film3.py 2>&1 | tee out/film3.txt;;
 jitter:*) f="out/$(echo $m | tr :/ __).txt"; python3 -u jitter.py $(echo ${m#jitter:} | tr "," " ") 2>&1 | tail -80 | tee $f;;
 upd:*) python3 -u upd.py $(echo ${m#upd:} | tr ',' ' ') 2>&1 | tail -120 | cut -c1-900 | tee "out/$(echo $m | tr :/, ___).txt";;
 upgrade) python3 -u upgrade.py 2>&1 | tail -30 | tee out/upgrade.txt;;
 words:*) f="out/$(echo $m | tr :/ __).txt"; python3 -u words.py ${m#words:} 2>&1 | tee $f;;
 gshots) python3 -u gshots.py 2>&1 | tee out/gshots.txt;;
 walk) (cd app && python3 -u tests/walkthrough.py --out ../out/walk) 2>&1 | tail -40 | cut -c1-300 | tee out/walk.txt; mv out/walk/geometry.json out/ 2>/dev/null; for n in result resultTop bonus one plus resetBonus zeroBonuses inventory amount fill door child plan ranked narrow found family filtered edit resetPlan added triple scope groups kinDone; do cp out/walk/frames/$n.png out/w_$n.png; done; cp out/walk/error.png out/w_error.png; rm -rf out/walk;;
 measure2) python3 -u measure2.py 2>&1 | tee out/measure2.txt;;
 measure) python3 -u measure.py 2>&1 | tee out/measure.txt;;
 voice) python3 -u voice.py app > out/voice.txt 2>&1; grep -vc "^V" out/voice.txt; grep -v "^V" out/voice.txt | tail -15;;
 pairs:*) f="out/$(echo $m | tr :/ __).txt"; python3 -u pairs.py $(echo ${m#pairs:} | tr "," " ") > $f 2>&1; grep -vc "^P" $f; grep -v "^P" $f | tail -15;;
 disturb:*) f="out/$(echo $m | tr :/ __).txt"; IFS=, read w e <<< "${m#disturb:}"; (cd app && python3 -u tests/disturb.py --site ../$w --engine $e --report) 2>&1 | tee $f;;
 prints) python3 -u prints.py > out/prints.txt 2>&1; grep -vc "^Q" out/prints.txt; grep -v "^Q" out/prints.txt | tail -15;;
 ask:*) f="out/$(echo $m | tr :/ __).txt"; IFS=, read w e <<< "${m#ask:}"; (cd app && python3 -u tests/ask.py --width $w --engine $e --screens ../out) 2>&1 | tail -25 | tee $f;;
 rep:*) f="out/$(echo $m | tr :/, ___).txt"; fc-match sans-serif | tee $f; (timeout 60 fc-list | grep -ci noto) | tee -a $f; for d in app cur app cur app cur app cur; do (cd $d && timeout 100 python3 -u tests/$(echo ${m#rep:} | tr "," " ")) 2>&1 | tail -1 | cut -c1-260 | sed "s/^/$d /" | tee -a $f; done;;
 one:*) f="out/$(echo $m | tr :/, ___).txt"; (cd app && timeout 600 python3 -u tests/$(echo ${m#one:} | tr "," " ")) 2>&1 | tail -60 | tee $f;;
 dataab) python3 -u dataab.py 2>&1 | tee out/dataab.txt;;
 gimg*) O=${m#gimg}; O=${O#:}; (cd app && timeout 780 python3 -u tests/score_images.py --out ../out/gi ${O:+--only $O}) 2>&1 | tail -60 | cut -c1-400 | tee out/gimg.txt; mv out/gi/guide out/guide 2>/dev/null; find out/guide -name '*.webp' | while read f; do mv $f out/$(echo ${f#out/guide/} | tr / _); done; rm -rf out/gi out/guide;;
 roll:*) # 前の値に戻した版で、main の検査をそのまま動かす
   python3 app/tools/aisho.py 2026-12-27; cp -r base/tests app/rolltests; f="out/$(echo $m | tr :/, ___).txt"; rm -rf app/tests; mv app/rolltests app/tests; python3 oldform.py app/tests; IFS=, read i k <<< "${m#roll:}"; python3 -u alltests.py app:$i:$k 2>&1 | tee $f;;
 rollnew:*) python3 app/tools/aisho.py 2026-12-27; f="out/$(echo $m | tr :/, ___).txt"; IFS=, read i k <<< "${m#rollnew:}"; python3 -u alltests.py app:$i:$k 2>&1 | tee $f;;
 mrg:*) # 比較の画面のPR(#45)と重ねた版で、その枝の検査を動かす
   (cd app && git apply --binary ../merged.patch && python3 tools/aisho.py); f="out/$(echo $m | tr :/, ___).txt"; case ${m#mrg:} in *.py*) (cd app && timeout 600 python3 -u tests/$(echo ${m#mrg:} | tr "," " ")) 2>&1 | tail -30 | tee $f;; *) IFS=, read i k <<< "${m#mrg:}"; python3 -u alltests.py app:$i:$k 2>&1 | tee $f;; esac;;
 cmpbefore) python3 -u cmpbefore.py 2>&1 | tee out/cmpbefore.txt;;
 bone:*) f="out/base_$(echo $m | tr :/, ___).txt"; (cd base && timeout 600 python3 -u tests/$(echo ${m#bone:} | tr "," " ")) 2>&1 | tail -12 | tee $f;;
 askcmp) python3 -u askcmp.py 2>&1 | tee out/askcmp.txt;;
 role) python3 -u role.py 2>&1 | tee out/role.txt;;
 load) python3 -u load.py 2>&1 | tee out/load.txt;;
 film) python3 -u film.py 2>&1 | tee out/film.txt;;
esac
