"""Did 'current' move because of the game itself? A player hurt early gets a lower live line. Compare the move by minutes played against expected."""
import pandas as pd
m=pd.read_pickle('/tmp/d/m.pkl'); m=m[(m.mk=='points')&((m.season==2024)|m.op.between(1.5,2.6)&m.op_u.between(1.5,2.6))]; m['mv']=m.line-m.oline; m['share']=pd.cut(m.minutes/m.em,[0,.35,.7,1,1.3,9]); print(m.groupby(['season','share'],observed=True).agg(n=('mv','size'),mean_move=('mv','mean'),down_2=('mv',lambda x:(x<=-2).mean()),line=('line','mean'),actual=('act','mean')).round(3).to_string())
