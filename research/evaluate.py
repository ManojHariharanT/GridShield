import numpy as np
from sklearn import metrics as m

def evaluate(y,p,threshold,leading):
    decisions=p>=threshold
    tn,fp,fn,tp=m.confusion_matrix(y,decisions,labels=[0,1]).ravel()
    out=dict(accuracy=m.accuracy_score(y,decisions),precision=m.precision_score(y,decisions,zero_division=0),
      recall=m.recall_score(y,decisions,zero_division=0),f1=m.f1_score(y,decisions,zero_division=0),
      f2=m.fbeta_score(y,decisions,beta=2,zero_division=0),ap=m.average_precision_score(y,p),
      roc_auc=m.roc_auc_score(y,p),mcc=m.matthews_corrcoef(y,decisions),fpr=fp/(fp+tn),
      tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp),threshold=threshold)
    order=np.argsort(-p,kind='stable')
    for k in [50,100,250,500]:
        if k<=len(y):
            hits=int(y[order[:k]].sum())
            out[f'precision_at_{k}']=hits/k
            out[f'recall_at_{k}']=hits/int(y.sum())
    for name,mask in [('long_gap',leading>=175),('short_gap',leading<175)]:
        out[name+'_n']=int(mask.sum())
        if y[mask].sum():
            out[name+'_recall']=float(m.recall_score(y[mask],decisions[mask]))
    return {k:float(v) if isinstance(v,np.generic) else v for k,v in out.items()}

def curves(y,p,threshold):
    fpr,tpr,_=m.roc_curve(y,p)
    precision,recall,_=m.precision_recall_curve(y,p)
    def thin(x):
        return np.asarray(x)[np.linspace(0,len(x)-1,min(150,len(x)),dtype=int)].tolist()
    return dict(roc=thin(np.column_stack([fpr,tpr])),pr=thin(np.column_stack([recall,precision])[::-1]),threshold=thin(threshold))
