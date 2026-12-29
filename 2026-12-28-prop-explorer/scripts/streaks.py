"""Arithmetic only: how many "N in a row" flags would coin flips give, and how wide is a small count? No price, line or result is read."""
from math import comb
print("Player-markets on the board = games x 14 players x 7 markets. 14 players a game is the count published in 163d23f; 7 markets is Ryan's list.")
for games in (3,7,12):
    n=games*14*7
    print(games,"games:",n,"player-markets |",", ".join("%d+ in a row, over or under: %.0f"%(k,2*n*.5**k) for k in (5,7,10)))
print("chance a fair coin lands 8+ of 10: %.1f%%; 4+ of 5: %.1f%%; 14+ of 20: %.1f%%"%tuple(100*sum(comb(n,i) for i in range(k,n+1))/2**n for k,n in((8,10),(4,5),(14,20))))
def w(k,n,z=1.96):
    p=k/n;c=(p+z*z/2/n)/(1+z*z/n);h=z*(p*(1-p)/n+z*z/4/n/n)**.5/(1+z*z/n);return "%d of %d: %.0f%% to %.0f%%"%(k,n,100*(c-h),100*(c+h))
print("95% ranges:",w(5,5),"|",w(8,10),"|",w(14,20),"|",w(20,30))
