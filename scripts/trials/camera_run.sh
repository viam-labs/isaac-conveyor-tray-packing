#!/usr/bin/env bash
# One camera-cost run: the line at full feed with triggered stills for MIN minutes; optionally two hand-set trays. usage: camera_run.sh NAME MIN [trays]
cd "$(dirname "$0")/../.."; N=$1; M=$2; O=${OUT:-out}/$N; mkdir -p $O
(timeout 600 .venv/bin/python scripts/line.py --minutes $M --seed 5 --reserve 24 > $O/line.log 2>&1 &)
(timeout 600 .venv/bin/python scripts/stills.py $O --minutes $M $STILLS > $O/stills.log 2>&1 &)
if [ -n "$3" ]; then sleep 70; timeout 90 .venv/bin/python scripts/set_tray.py t1 --mode gap --first 88 2>&1 | grep RESULT; timeout 90 .venv/bin/python scripts/set_tray.py t2 --mode good --first 72 2>&1 | grep RESULT; fi
while pgrep -f "scripts/line.py --minutes $M --seed 5" >/dev/null || pgrep -f "scripts/stills.py $O" >/dev/null; do sleep 5; done
grep "^TRAY" $O/line.log | grep -v '"seated": \[\]' | cut -c1-400; grep "^ORDER" $O/line.log | cut -c1-200 | sort | uniq -c | head -6; grep "^RESULT\|Error" $O/line.log $O/stills.log | cut -c1-1100
