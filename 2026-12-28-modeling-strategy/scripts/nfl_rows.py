import sys,pickle; sys.path.insert(0,'/tmp/w/repo')
import nfl_winprob as n
rows=n.collect(range(2010,2026)); t=n.walk_forward(rows); pickle.dump((rows,t),open('/tmp/w/nfl.pkl','wb')); c=n.scorecard(t); print(len(rows),len(t),c['log_loss'],c['price'])
