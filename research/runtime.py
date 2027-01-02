import json
import threading
import time
import numpy as np
from model import parse_input
from .preprocessing import clean,sequence
from .feature_engineering import features

class ExperimentalEngine:
    def __init__(self,path):
        import keras
        import xgboost as xgb
        self.config=c=json.loads((path/'inference_config.json').read_text())
        self.dates=c['date_columns']
        self.threshold=float(c['threshold'])
        self.encoder=keras.models.load_model(path/'encoder.keras',compile=False,safe_mode=True)
        self.booster=xgb.Booster(params={'nthread':2})
        self.booster.load_model(path/'xgb_hybrid.json')
        self.best=int(c['best_iteration'])+1
        self.lock=threading.Lock()
        self.global_rank,self.global_n=[],0
        if self.encoder.output_shape[-1]!=c['embedding_dim'] or self.booster.num_features()!=c['embedding_dim']+len(c['feature_names']) or not 0<=self.threshold<=1:
            raise ValueError('Experimental bundle incompatible.')

    def predict(self,item):
        import xgboost as xgb
        start=time.perf_counter()
        name,raw=parse_input(item,self.dates)
        c=self.config
        raw=raw[None,:]
        x=clean(raw,c['method'])
        f,keys=features(x,raw,self.dates)
        if keys!=c['feature_names']:
            raise ValueError('Feature layout changed.')
        with self.lock:
            emb=self.encoder(sequence(x,raw,c),training=False).numpy()
            dm=xgb.DMatrix(np.hstack([emb,f]).astype('float32'))
            def value(**kw):
                return self.booster.predict(dm,iteration_range=(0,self.best),**kw)[0]
            score=float(value())
            margin=float(value(output_margin=True))
            shap=value(pred_contribs=True)
        n=c['embedding_dim']
        attrs=[dict(name='Bi-LSTM temporal embedding',value=None,shap=float(shap[:n].sum()))]
        attrs.extend(dict(name=k,value=float(f[0,i]),shap=float(shap[n+i])) for i,k in enumerate(keys))
        attrs.sort(key=lambda a:abs(a['shap']),reverse=True)
        base=float(shap[-1])
        return dict(consumer_id=name,score=score,flagged=score>=self.threshold,threshold=self.threshold,
            attributions=attrs,global_rank=[],global_n=0,features=dict(zip(keys,map(float,f[0]))),shap_units='log-odds',
            margin=margin,base_margin=base,additivity_error=abs(margin-base-sum(a['shap'] for a in attrs)),
            observed_days=int(np.isfinite(raw).sum()),timesteps=len(self.dates),latency_ms=round(1000*(time.perf_counter()-start),2),trees=self.best)
