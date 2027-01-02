"""Fit all shared quantities on the training consumers. Same transform at inference."""
import csv
import json
from pathlib import Path
import numpy as np
import pandas as pd

def read_data(path):
    dates=json.loads((Path(__file__).resolve().parents[1]/'models/inference_config.json').read_text())['date_columns']
    with open(path,encoding='utf-8-sig',newline='') as file:
        header=next(csv.reader(file))
    if sorted(header)!=sorted(dates+['CONS_NO','FLAG']):
        raise ValueError('Expected unique CONS_NO, FLAG and exact V1 date headers.')
    df=pd.read_csv(path,dtype={'CONS_NO':str})
    ids=df.CONS_NO.str.strip()
    if ids.isna().any() or ids.eq('').any() or ids.duplicated().any() or set(df.FLAG.unique())!={0,1}:
        raise ValueError("Use unique consumer references and binary labels.")
    values=df[dates].to_numpy(dtype=float)
    if np.isinf(values).any() or np.isnan(values).all(axis=1).any():
        raise ValueError("Remove infinite or entirely unobserved records.")
    return values,df.FLAG.to_numpy(dtype=int),dates

def clean(raw,method):
    x=np.clip(np.asarray(raw,float),0,500)
    q1,q3=np.nanquantile(x,[.25,.75],axis=1,keepdims=True)
    spread=1.5*(q3-q1)
    x=np.clip(x,np.maximum(q1-spread,0),q3+spread)
    if method=='median':
        return np.where(np.isnan(x),np.nanmedian(x,axis=1,keepdims=True),x)
    df=pd.DataFrame(x)
    if method=='interpolate':
        return df.interpolate(axis=1,limit_direction='both').to_numpy()
    if method not in ('fill','mask'):
        raise ValueError('Unknown imputation method')
    return df.ffill(axis=1).bfill(axis=1).to_numpy()

def gap_age(mask):
    pos=np.arange(1,mask.shape[1]+1)
    return pos-np.maximum.accumulate(np.where(mask,0,pos),axis=1)

def fit_scale(x):
    from sklearn.preprocessing import MinMaxScaler
    scaler=MinMaxScaler().fit(x)
    return {'scale':scaler.scale_.tolist(),'offset':scaler.min_.tolist()}

def sequence(x,raw,conf):
    channels=[x*np.asarray(conf['scale'])+np.asarray(conf['offset'])]
    if conf['method']=='mask':
        mask=np.isnan(raw)
        age=gap_age(mask)
        channels.extend([mask,age/x.shape[1],np.minimum.accumulate(mask,axis=1)])
    return np.stack(channels,axis=-1).astype('float32')[:,::conf['stride']].copy()
