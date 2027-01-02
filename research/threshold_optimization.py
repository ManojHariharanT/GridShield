import numpy as np
from sklearn.metrics import precision_recall_curve

def choose(y_validation,scores,objective='f1'):
    p,r,t=precision_recall_curve(y_validation,scores)
    beta={'f1':1,'f2':2}[objective]
    metric=(1+beta**2)*p*r/(beta**2*p+r+1e-12)
    i=int(np.argmax(metric[:-1]))
    return float(t[i]),np.column_stack([t,metric[:-1]]).tolist()
