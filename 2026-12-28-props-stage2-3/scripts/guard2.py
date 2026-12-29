"""Locks and dates for stage 2. Nothing real is asked for, checked or read without ../REGISTRATION.json: status REGISTERED, stage 2, Ryan's
approval, and the sha256 of every file in FILES, stage 1's frozen code and published result included. Made-up data works as in stage 1:
a SYNTHETIC file, its own REGISTRATION.json, game ids starting with 9."""
import sys,json,pathlib,datetime as dt
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; OLD=ROOT.parent/'2026-12-28-props-stage1-2'; RESULT=ROOT.parent/'2026-12-28-props-stage1-result'
sys.path.insert(0,str(OLD/'scripts'))
from guard import Stop,sha,real_or_made_up
FILES=['STAGE2-DEFINITION.md']+[f'scripts/{f}' for f in('guard2.py','collect2.py','stage2.py')]+[f'../{OLD.name}/{f}' for f in('PROPOSED-REGISTRATION.md','REGISTRATION.json','evidence/frozen_fit.json','scripts/guard.py','scripts/lib.py','scripts/stage1.py')]+[f'../{RESULT.name}/{f}' for f in('CHECK.json','results.txt')]
STAGE,PAST=2027,2026; day=dt.date.fromisoformat
ASK={PAST:(day('2025-10-01'),day('2026-04-12')),STAGE:(day('2026-10-01'),day('2026-12-26'))}   # first and last day ever asked for: 2025-26 ends before the play-in, 2026-27 before the protected games
OPEN,LAST=day('2026-10-27'),day('2026-12-26')   # the bets' own window; October 1 to 26 is history only
STAGE1=('CHECK.json','results.txt')
NAMES=['schedule_2026.json','schedule_2027.json','box_2026.parquet','box_2027.parquet','openings.json.gz']   # exactly these are frozen, checked and read
def exact(j):
    """the frozen fingerprints, or stop: five known names, no more, no fewer, none swapped"""
    if not isinstance(j,dict) or set(j)!=set(NAMES): raise Stop(f'FINGERPRINT: the frozen list must name exactly {", ".join(NAMES)}')
    return j
def registered(data=None):
    syn=data is not None and (pathlib.Path(data)/'SYNTHETIC').exists(); f=(pathlib.Path(data) if syn else ROOT)/'REGISTRATION.json'
    if not f.exists(): raise Stop('NOT REGISTERED: there is no stage 2 REGISTRATION.json')
    r=json.loads(f.read_text())
    if r.get('status')!='REGISTERED' or r.get('stage')!=2: raise Stop('NOT REGISTERED: the registration does not open stage 2')
    if not syn and not r.get('approved_by_ryan'): raise Stop("NOT REGISTERED: Ryan's approval is not recorded")
    for p in FILES:
        if r.get('files',{}).get(p)!=sha(ROOT/p): raise Stop(f'FINGERPRINT: {p} is not the registered file')
    if not syn and r.get('stage1')!={k:sha(RESULT/k) for k in STAGE1}: raise Stop('FINGERPRINT: the stage 1 record is not the published one')
    return r,syn
