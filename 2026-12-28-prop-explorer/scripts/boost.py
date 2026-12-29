"""Arithmetic only: how large a built-in charge can a profit boost pay for? No price, line or result is read."""
def covers(dec,b): return 1-dec/(1+(dec-1)*(1+b))
print("Largest charge a boost pays for, by total odds before the boost (stake back + winnings, winnings raised by the boost)")
for a in(200,300,400,600,1000):
    d=1+a/100; print("+%d"%a,"|"," ".join("%d%%: %.1f%%"%(100*b,100*covers(d,b)) for b in(.2,.25,.3,.5,1)))
print("\nCharge that builds up when legs in different games are multiplied, if each leg carries the same margin")
for name,m in(("player props, 7.0% margin (be876fe)",.070),("NBA moneylines, 4.1% margin (movement plan)",.041)):
    print(name,"|"," ".join("%d legs: %.1f%%"%(k,100*(1-1/(1+m)**k)) for k in(1,2,3,4,5,6)))
