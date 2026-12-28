"""Nothing real runs without a registration. A registration is ../REGISTRATION.json with status REGISTERED, stage 1, and the sha256 of every
file named in FILES plus the openings file. Made-up data carries a file named SYNTHETIC, its own REGISTRATION.json, and game ids starting with 9;
real game ids start with 4, so made-up and real data cannot be swapped."""
import json,hashlib,pathlib
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent
FILES=['PROPOSED-REGISTRATION.md','evidence/frozen_fit.json','scripts/guard.py','scripts/schedule.py','scripts/lib.py','scripts/stage1.py']
class Stop(Exception): pass
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def registered(data=None):
    """returns (registration, synthetic). Raises Stop unless everything matches."""
    syn=data is not None and (pathlib.Path(data)/'SYNTHETIC').exists(); f=(pathlib.Path(data) if syn else ROOT)/'REGISTRATION.json'
    if not f.exists(): raise Stop('NOT REGISTERED: there is no REGISTRATION.json')
    r=json.loads(f.read_text())
    if r.get('status')!='REGISTERED' or r.get('stage')!=1: raise Stop('NOT REGISTERED: the registration does not open stage 1')
    if not syn and not r.get('approved_by_ryan'): raise Stop("NOT REGISTERED: Ryan's approval is not recorded")
    for p in FILES:
        if r.get('files',{}).get(p)!=sha(ROOT/p): raise Stop(f'FINGERPRINT: {p} is not the registered file')
    return r,syn
def real_or_made_up(ids,syn):
    if not all(str(i).startswith('9' if syn else '4') for i in ids): raise Stop('made-up and real game ids are mixed')
