"""Made-up rows only. python test_sides.py"""
import sys,copy,random; from sides import *
A={'$ref':'http://x/athletes/7?lang=en'}; bad=n=0
def row(t,L,d,a,show=None,late=None): return dict(type=dict(name=t),athlete=A,open=dict(target=dict(value=L,displayValue=show or str(L))),odds=dict(decimal=dict(open=d,value=late or d),american=dict(open=a,value=a)))
O,U=row('Total Rebounds',5.5,'1.87','-115'),row('Total Rebounds',5.5,'1.95','-105'); M=row('Rebounds Milestones',6.0,'1.87','-115','6+'); one=lambda *R:next(iter(game(copy.deepcopy(list(R))).values()))[0]
def check(what,got,want):
    global bad,n; n+=1; bad+=got!=want; print('PASS' if got==want else f'FAIL ({got})',what)
def but(r,f): r=copy.deepcopy(r); f(r); return r
def no(k): return lambda r:r['odds'][k].pop('open')
def put(k,v): return lambda r:r['odds'][k].update(open=v)
check('named bet equals the first row',one(O,U,M),FIRST); check('rows reversed: the second row is the over, order is never assumed',one(U,O,M),SECOND); check('milestone sent first, or between the rows',[one(M,O,U),one(O,M,U)],[FIRST]*2)
check('first row and milestone both without a price',one(but(O,no('decimal')),U,but(M,no('decimal'))),WHY[1]); check('second row without a price',one(O,but(U,no('decimal')),M),WHY[1]); check('  or without its American price',one(O,but(U,no('american')),M),WHY[1]); check('milestone without a price',one(O,U,but(M,no('decimal'))),WHY[6])
for v in('NaN','Infinity','',None,'1.0','0','-1.87','EVEN',True): check(f'opening price {v!r} on the first row, the milestone the same',one(but(O,put('decimal',v)),U,but(M,put('decimal',v))),WHY[1])
check('odds field missing altogether',one({k:v for k,v in O.items() if k!='odds'},U,M),WHY[1]); check('opening line missing',one(but(O,lambda r:r.update(open={})),U,M),WHY[1])
M2=but(M,lambda r:(put('decimal','1.95')(r),put('american','-105')(r))); check('two milestones at one threshold, one equal to each row, in both orders',[one(O,U,M,M2),one(O,U,M2,M)],[WHY[7]]*2); check('  the second one without a price',one(O,U,M,but(M,no('decimal'))),WHY[6]); check('the same milestone sent twice agrees with itself',one(O,U,M,M),FIRST)
check('no milestone: the player-market is still counted',one(O,U),WHY[4]); check('only a milestone for another statistic',one(O,U,but(M,lambda r:r['type'].update(name='Assists Milestones'))),WHY[4]); check("another player's milestone",one(O,U,but(M,lambda r:r.update(athlete={'$ref':'http://x/athletes/8'}))),WHY[4]); check('another threshold',one(O,U,but(M,lambda r:r['open']['target'].update(displayValue='7+'))),WHY[5]); check('a milestone whose threshold cannot be read',one(O,U,but(M,lambda r:r['open']['target'].update(displayValue='Yes'))),WHY[5])
check('two rows priced alike',one(O,O,M),WHY[3]); check('one row only, and three rows',[one(O,M),one(O,U,U,M)],[WHY[0]]*2); check('two opening lines',one(O,but(U,lambda r:r['open']['target'].update(value=6.5)),M),WHY[2]); check('equal only after rounding to three decimals: neither',one(but(O,put('decimal','1.8696')),U,but(M,put('decimal','1.87'))),WHY[8]); check('decimal equal, American not: neither',one(O,U,but(M,put('american','-116'))),WHY[8])
check('a latest price that says the opposite changes nothing',one(but(O,lambda r:r['odds']['decimal'].update(value='9')),but(U,lambda r:r['odds']['decimal'].update(value='1.87')),M),FIRST)
print(f'\n{n-bad} of {n} passed'); sys.exit(bad>0)
