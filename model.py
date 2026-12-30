"""Inference contract for GridShield_Colab_Rerun.ipynb (MinMaxScaler version)."""
import csv, io, json, math, threading, os
from contextlib import nullcontext
from pathlib import Path
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
import pandas as pd

FEATURES = ['mean','std','min','max','skewness','kurtosis','cv','rolling_7d_var_mean','peak_offpeak_ratio','zero_days_ratio','missing_ratio']

def parse_input(payload, dates):
    if 'csv' in payload:
        reader = csv.DictReader(io.StringIO(payload['csv'].lstrip('\ufeff')))
        headers = reader.fieldnames or []
        if len(set(headers)) != len(headers): raise ValueError('Duplicate CSV columns')
        if set(dates) != set(headers)-{'CONS_NO','FLAG'}: raise ValueError('CSV date columns must match the training date columns exactly; use the input template.')
        row = next(reader, None)
        if row is None or next(reader, None) is not None: raise ValueError('Upload exactly one consumer row.')
        if None in row or any(row[k] is None for k in dates): raise ValueError('Invalid CSV row length.')
        values = [row[k] for k in dates]; meter = row.get('CONS_NO') or 'Uploaded consumer'
    else:
        values = payload.get('readings'); meter = payload.get('consumer_id','Uploaded consumer')
    if not isinstance(values,list) or len(values)!=len(dates): raise ValueError(f'Expected {len(dates)} daily readings in training date order.')
    def number(v):
        if v is None or (isinstance(v,str) and v.strip().lower() in ('','nan','na','null')): return np.nan
        if isinstance(v,bool): raise ValueError('Readings must be numbers or null.')
        try: n=float(v)
        except (TypeError,ValueError): raise ValueError('Readings must be numbers or null.')
        if not math.isfinite(n): raise ValueError('Infinite reading is not allowed.')
        return n
    return str(meter)[:120], np.array([number(v) for v in values],dtype=float)

def preprocess(raw, dates, median):
    # Same order and formulas as rerun notebook; missingness from raw values.
    s=pd.Series(raw,index=dates,dtype=float).clip(upper=500)
    q1,q3=s.quantile(.25),s.quantile(.75); iqr=q3-q1
    s=s.clip(lower=max(0,q1-1.5*iqr),upper=q3+1.5*iqr).ffill().bfill()
    s=s.fillna(s.median()).fillna(median)
    X=s.to_frame().T; a=np.sort(X.values,axis=1); n=len(dates)
    f=pd.DataFrame(index=X.index)
    for name in ['mean','std','min','max']: f[name]=getattr(X,name)(axis=1)
    f['skewness']=X.skew(axis=1); f['kurtosis']=X.kurtosis(axis=1)
    f['cv']=f['std']/(f['mean']+1e-6)
    f['rolling_7d_var_mean']=X.T.rolling(window=7).var().T.mean(axis=1).clip(upper=500)
    f['peak_offpeak_ratio']=np.clip(a[:,int(n*.9):].mean(axis=1)/(a[:,:int(n*.1)].mean(axis=1)+.5),0,100)
    f['zero_days_ratio']=(X==0).sum(axis=1)/n
    f['missing_ratio']=np.isnan(raw).mean()
    f=f[FEATURES].replace([np.inf,-np.inf],np.nan).fillna(0)
    return X.values, f.values

class Engine:
    def __init__(self, directory):
        directory=Path(directory)
        self.config=json.loads((directory/'inference_config.json').read_text())
        c=self.config; self.dates=c['date_columns']; self.threshold=float(c['threshold'])
        self.scale=np.asarray(c['scaler_scale'],dtype=float); self.offset=np.asarray(c['scaler_min'],dtype=float)
        if c['feature_names']!=FEATURES or c['embedding_dim']!=64 or c['preprocessing']!='gridshield_rerun_minmax_v1': raise ValueError('Incompatible model bundle')
        if len(self.dates)<10 or len(set(self.dates))!=len(self.dates) or self.scale.shape!=(len(self.dates),) or self.offset.shape!=self.scale.shape or not np.isfinite(self.scale).all() or not np.isfinite(self.offset).all() or not math.isfinite(c['train_global_median']) or not 0<=self.threshold<=1: raise ValueError('Invalid preprocessing metadata')
        # Keras 3 supports inference with TensorFlow or PyTorch.
        os.environ.setdefault("KERAS_BACKEND", "tensorflow")
        os.environ.setdefault("OMP_NUM_THREADS", "2")
        os.environ.setdefault("MKL_NUM_THREADS", "2")
        import keras
        from keras import ops
        # Use bounded CPU parallelism and disable gradients during inference.
        self.inference_context = nullcontext
        if keras.backend.backend() == 'torch':
            import torch
            torch.set_num_threads(1)
            self.inference_context = torch.no_grad
        @keras.utils.register_keras_serializable(package='gridshield')
        class AttentionLayer(keras.layers.Layer):
            def build(self,input_shape):
                self.W=self.add_weight(name='attention_weight',shape=(input_shape[-1],1),initializer='random_normal',trainable=True)
                self.b=self.add_weight(name='attention_bias',shape=(input_shape[1],1),initializer='zeros',trainable=True)
                super().build(input_shape)
            def call(self,x):
                a=ops.softmax(ops.tanh(ops.matmul(x,self.W)+self.b),axis=1)
                return ops.sum(x*a,axis=1)
        from xgboost import XGBClassifier
        self.model=keras.models.load_model(directory/'GridShield_BiLSTM.h5',compile=False,custom_objects={'AttentionLayer':AttentionLayer,'gridshield>AttentionLayer':AttentionLayer})
        self.encoder=keras.Model(self.model.input,self.model.get_layer('attention').output)
        self.encode = lambda x: self.encoder(x,training=False)
        if keras.backend.backend() == 'tensorflow':
            import tensorflow as tf
            self.encode = tf.function(self.encode, reduce_retracing=True)
        self.clf=XGBClassifier(); self.clf.load_model(directory/'xgb_hybrid.json'); self.booster=self.clf.get_booster(); self.booster.set_param({"nthread": 2})
        self.best=int(c['best_iteration'])+1
        if self.model.input_shape[1:]!=(len(self.dates),1) or self.encoder.output_shape[-1]!=64 or self.booster.num_features()!=75 or not 0<self.best<=self.booster.num_boosted_rounds(): raise ValueError('Model shapes or tree count do not match metadata')
        self.global_rank=c.get('global_rank',[]); self.global_n=c.get('global_n',0); self.lock=threading.Lock()
    def predict(self, payload):
        import xgboost as xgb
        import time
        meter,raw=parse_input(payload,self.dates)
        if np.isnan(raw).all(): raise ValueError('At least one observed reading is required for a meaningful prediction.')
        started=time.perf_counter()
        X,F=preprocess(raw,self.dates,self.config['train_global_median'])
        seq=(X*self.scale+self.offset).astype('float32')[...,None]
        with self.lock, self.inference_context():
            import keras
            emb=keras.ops.convert_to_numpy(self.encode(seq))
            H=np.hstack([emb,F]).astype('float32')
            dm=xgb.DMatrix(H,feature_names=self.booster.feature_names)
            rng=(0,self.best)
            score=float(self.booster.predict(dm,iteration_range=rng)[0])
            margin=float(self.booster.predict(dm,output_margin=True,iteration_range=rng)[0])
            sv=self.booster.predict(dm,pred_contribs=True,iteration_range=rng)[0]
        base=float(sv[-1]); grouped=[{'name':'Bi-LSTM temporal embedding','value':None,'shap':float(sv[:64].sum())}]+[{'name':k,'value':float(F[0,i]),'shap':float(sv[64+i])} for i,k in enumerate(FEATURES)]
        grouped.sort(key=lambda v:abs(v['shap']),reverse=True)
        residual=abs(base+sum(x['shap'] for x in grouped)-margin)
        return {'consumer_id':meter,'score':score,'threshold':self.threshold,'flagged':score>=self.threshold,'base_margin':base,'margin':margin,'shap_units':'log-odds','attributions':grouped,'additivity_error':residual,'features':dict(zip(FEATURES,map(float,F[0]))),'observed_days':int(np.isfinite(raw).sum()),'timesteps':len(raw),'latency_ms':round((time.perf_counter()-started)*1000,1),'trees':self.best,'global_rank':self.global_rank,'global_n':self.global_n}
