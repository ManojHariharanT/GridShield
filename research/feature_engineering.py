import numpy as np
import pandas as pd
from .preprocessing import gap_age

def features(x,raw,dates):
    def avg(a):
        return a.mean(axis=1)
    n=x.shape[1]
    missing=np.isnan(raw)
    mean=avg(x)
    std=x.std(axis=1)
    df=pd.DataFrame(x)
    idx=pd.to_datetime(dates,format='%Y/%m/%d')
    def variation(keys):
        return df.T.groupby(keys).mean().std(ddof=0).to_numpy()
    q1,median,q3=np.percentile(x,[25,50,75],axis=1)
    delta=np.diff(x,axis=1)
    total=x.sum(axis=1,keepdims=True)
    p=x/(total+1e-8)
    week=min(7,n//3)
    prev=df.T.rolling(week).mean().to_numpy().T[:,week-1:]
    change=prev[:,week:]-prev[:,:-week]
    order=np.sort(x,axis=1)
    t=np.arange(n)-np.mean(np.arange(n))
    f=dict(mean=mean,std=std,min=x.min(axis=1),max=x.max(axis=1),skewness=df.skew(axis=1),kurtosis=df.kurtosis(axis=1),
        cv=std/(mean+1e-6),rolling_7d_var_mean=df.T.rolling(week).var().mean(),
        peak_offpeak_ratio=avg(order[:,int(.9*n):])/(avg(order[:,:max(1,n//10)])+.5),
        zero_days_ratio=avg(raw==0),missing_ratio=avg(missing),completeness=avg(~missing),
        zero_streak=gap_age(raw==0).max(axis=1),longest_gap=gap_age(missing).max(axis=1),
        leading_gap=np.argmax(~missing,axis=1),mean_gap_age=avg(gap_age(missing)),
        monthly_variation=variation(idx.to_period('M')),weekly_variation=variation(idx.to_period('W')),
        seasonal_variation=variation(idx.month),slope=(x@t)/(t@t),
        sudden_reduction=avg(delta<-.5*np.maximum(.5,x[:,:-1])),
        autocorrelation=avg((x[:,:-1]-mean[:,None])*(x[:,1:]-mean[:,None]))/(std**2+1e-6),
        entropy=-(p*np.log(p+1e-12)).sum(axis=1)/np.log(n),
        recent_ratio=avg(x[:,-min(n//2,30):])/(avg(x[:,:-min(n//2,30)])+.5),
        change_points=avg(np.abs(change)>std[:,None]),largest_shift=np.max(np.abs(change),axis=1),
        median_absolute_deviation=np.median(abs(x-median[:,None]),axis=1),interquartile_range=q3-q1,
        unusual_changes=avg(np.abs(delta)>2*std[:,None]))
    frame=pd.DataFrame(f).replace([np.inf,-np.inf],0).fillna(0)
    return frame.to_numpy(dtype='float32'),list(frame)
