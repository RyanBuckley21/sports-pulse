# the checklist's repair path, with the registered forecast program itself, on games to December 21
P=/tmp/mv/v/bin/python; T=/tmp/fin/nba_may_reading_kit/report_inspector.py; cd /tmp/rh/repo; export PYTHONDONTWRITEBYTECODE=1
R=$($P -c "
import csv,json
ref={g['report'] for g in json.load(open('tools/nba_movement/reference.json'))['games'].values()}
import collections
c=collections.Counter(r['used'] for r in csv.DictReader(open('/tmp/rh/games.csv')) if r['minutes_older']=='0' and r['used'] not in ref); print(c.most_common(1)[0][0])")
W=/tmp/rh/work2; rm -rf $W; mkdir $W; cp -r /tmp/rh/work/. $W/
echo "report chosen for damage: $R"; head -c 40000 /tmp/rh/work/reports/$R.pdf > $W/reports/$R.pdf
model() { $P -m tools.nba_movement.model --decisions /tmp/rh/d_rehearsal.json --out /tmp/rh/f2.json --work $W > /tmp/rh/m2.log 2>&1; echo "forecast program: exit $?; $(grep -E '^[A-Za-z.]*Error' /tmp/rh/m2.log | tail -1 | cut -c1-90)$(grep 'sha256' /tmp/rh/m2.log)"; }
look() { $P $T reports --repo /tmp/rh/repo --decisions /tmp/rh/d_rehearsal.json --work $W $1 > /tmp/rh/l2.txt; echo "inspector: exit $?"; grep -A2 "GAMES to look" /tmp/rh/l2.txt | cut -c1-150; grep "new run would" /tmp/rh/l2.txt; }
rm -f /tmp/rh/f2.json; model; look
echo "-- both files deleted"; rm $W/reports/$R.pdf $W/reports/$R.pdf.json; look
model; look "--forecasts /tmp/rh/f2.json"
cmp /tmp/rh/f_rehearsal.json /tmp/rh/f2.json && echo "forecasts file identical to the first one"
