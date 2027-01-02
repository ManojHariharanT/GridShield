"""Run with python -m research.train. This module never writes the live registry."""
import argparse
import hashlib
import json
import random
import tempfile
from datetime import datetime
from pathlib import Path
from time import perf_counter
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from .preprocessing import read_data,clean,fit_scale,sequence
from .feature_engineering import features
from .threshold_optimization import choose
from .evaluate import evaluate,curves

ROOT=Path(__file__).resolve().parent
HYBRIDS={'weighted','smote','tomek'}
NEURAL=HYBRIDS|{'bilstm','attention'}

def write(path,obj):
    path.write_text(json.dumps(obj,allow_nan=False,indent=2,default=lambda x:x.item()))

def recurrent(seq,y,train,val,params,config,seed,attention):
    import keras
    L=keras.layers
    keras.backend.clear_session()
    keras.utils.set_random_seed(seed)
    inp=keras.Input(shape=seq.shape[1:])
    z=inp
    for units in (params['units'],max(2,params['units']//2)):
        z=L.Bidirectional(L.LSTM(units,return_sequences=True,dropout=params['dropout']))(z)
        z=L.LayerNormalization()(z)
    if attention:
        weights=L.Softmax(axis=1)(L.Dense(1,activation='tanh')(z))
        summary=L.Flatten()(L.Dot(axes=(1,1))([weights,z]))
    else:
        summary=L.GlobalAveragePooling1D()(z)
    embedding=keras.Model(inp,summary)
    out=L.Dense(1,activation='sigmoid')(L.Dropout(params['dropout'])(summary))
    net=keras.Model(inp,out)
    net.compile(optimizer=keras.optimizers.Adam(params['lr']),loss='binary_crossentropy',metrics=[keras.metrics.AUC(name='ap',curve='PR')])
    ratio=(y[train]==0).sum()/(y[train]==1).sum()
    net.fit(seq[train],y[train],validation_data=(seq[val],y[val]),batch_size=params['batch'],epochs=config['epochs'],
        class_weight={0:1.,1:float(ratio)},verbose=0,callbacks=[keras.callbacks.EarlyStopping(monitor='val_ap',mode='max',patience=config['patience'],restore_best_weights=True)])
    return net,embedding

def fit(method,model,seed,params,cfg,raw,y,dates,train,val,folder):
    """Return an inference function. Never request held-out scores during search."""
    from xgboost import XGBClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import RandomForestClassifier
    import joblib
    start=perf_counter()
    n_jobs=cfg['threads']
    x=clean(raw,method)
    spec=dict(method=method,stride=params['stride'],date_columns=dates,**fit_scale(x[train]))
    # Fit encoder and hybrid classifier on disjoint parts of the training fold.
    if model in HYBRIDS:
        enc,head=train_test_split(train,test_size=.5,stratify=y[train],random_state=seed)
    else:
        enc=head=train

    if model in NEURAL:
        seq=sequence(x,raw,spec)
        net,encoder=recurrent(seq,y,enc,val,params,cfg,seed,model!='bilstm')
        if model not in HYBRIDS:
            net.save(folder/'network.keras')
            return lambda ix:net.predict(seq[ix],batch_size=params['batch'],verbose=0).ravel(),spec,perf_counter()-start
        encoder.save(folder/'encoder.keras')
    f,names=features(x,raw,dates)
    spec.update(feature_names=names,embedding_dim=0)
    if model in HYBRIDS:
        spec['embedding_dim']=int(encoder.output_shape[-1])
        def inputs(ix):
            return np.hstack([encoder.predict(seq[ix],batch_size=params['batch'],verbose=0),f[ix]]).astype('float32')
    else:
        def inputs(ix):
            return f[ix]
    X=inputs(head)
    Y=y[head]
    valid=inputs(val)
    weight=float((Y==0).sum()/(Y==1).sum()*params['weight'])
    if model in ('smote','tomek'):
        from imblearn.over_sampling import SMOTE
        from imblearn.combine import SMOTETomek
        sampler=SMOTE(random_state=seed,k_neighbors=min(5,int(Y.sum())-1))
        if model=='tomek':
            sampler=SMOTETomek(smote=sampler,random_state=seed,n_jobs=n_jobs)
        X,Y=sampler.fit_resample(X,Y)
        weight=1.
    if model=='logistic':
        clf=make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,class_weight={0:1.,1:weight},random_state=seed)).fit(X,Y)
    elif model=='forest':
        clf=RandomForestClassifier(n_estimators=params['n_estimators'],max_depth=params['max_depth'],random_state=seed,class_weight={0:1.,1:weight},n_jobs=n_jobs).fit(X,Y)
    elif model=='lightgbm':
        import lightgbm as lgb
        clf=lgb.LGBMClassifier(learning_rate=params['learning_rate'],n_estimators=params['n_estimators'],n_jobs=n_jobs,max_depth=params['max_depth'],scale_pos_weight=weight,random_state=seed,verbosity=-1)
        clf.fit(X,Y,eval_set=[(valid,y[val])],eval_metric='average_precision',callbacks=[lgb.early_stopping(cfg['tree_patience'],verbose=False)])
    elif model=='catboost':
        from catboost import CatBoostClassifier
        clf=CatBoostClassifier(depth=params['max_depth'],learning_rate=params['learning_rate'],iterations=params['n_estimators'],random_seed=seed,scale_pos_weight=weight,thread_count=n_jobs,verbose=False,allow_writing_files=False)
        clf.fit(X,Y,eval_set=(valid,y[val]),early_stopping_rounds=cfg['tree_patience'])
    else:
        tree={k:params[k] for k in ('learning_rate','max_depth','n_estimators','min_child_weight','subsample','colsample_bytree','reg_lambda','reg_alpha')}
        clf=XGBClassifier(**tree,n_jobs=n_jobs,random_state=seed,scale_pos_weight=weight,eval_metric='aucpr',early_stopping_rounds=cfg['tree_patience'])
        clf.fit(X,Y,eval_set=[(valid,y[val])],verbose=False)
        spec['best_iteration']=int(clf.best_iteration)
        clf.save_model(folder/'xgb_hybrid.json')
    if 'best_iteration' not in spec:
        joblib.dump(clf,folder/'comparison.joblib')
    return lambda ix:clf.predict_proba(inputs(ix))[:,1],spec,perf_counter()-start

def export(folder,conf,record,version):
    if not (folder/'encoder.keras').exists():
        return
    conf['threshold']=record['threshold']
    write(folder/'inference_config.json',conf)
    manifest=dict(version=version,format='V2',threshold=conf['threshold'],metrics=record,training=conf['training'],
        files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file() and p.name!='model_registry.json'})
    write(folder/'model_registry.json',manifest)

def fixture():
    # Development data has no connection to field performance or application demos.
    rng=np.random.default_rng(71)
    raw=rng.gamma(2,4,size=(160,42))
    raw[rng.random(raw.shape)<.1]=np.nan
    labels=np.array([0,0,0,1]*40)
    dates=[d.strftime('%Y/%m/%d') for d in pd.date_range('2014-01-01',periods=42)]
    return raw,labels,dates

def run(args):
    cfg=json.loads(Path(args.config).read_text())
    smoke=args.fixture
    if not smoke and not args.csv:
        raise SystemExit("Pass --csv PATH or --fixture.")
    if smoke:
        cfg.update(epochs=1,trials=1,seeds=[42],methods=['mask'],tree_patience=2)
        cfg['search'].update(units=[4],stride=[1],batch=[32],n_estimators=[6])
    if args.models:
        cfg['models']=args.models.split(',')
    if args.methods:
        cfg['methods']=args.methods.split(',')
    if not set(cfg['methods'])<={'mask','fill','median','interpolate'}:
        raise ValueError('Unknown imputation method')
    if args.trials:
        cfg['trials']=args.trials
    if args.seeds:
        cfg['seeds']=list(map(int,args.seeds.split(',')))
    if cfg['trials']<1 or not cfg['seeds'] or not cfg['methods']:
        raise ValueError('Choose at least one trial, method and seed.')
    if not set(cfg['models'])<=NEURAL|{'xgboost','logistic','forest','lightgbm','catboost'}:
        raise ValueError('Unknown model family')
    raw,y,dates=fixture() if smoke else read_data(args.csv)
    if not smoke and len(y)!=42372:
        raise ValueError('Expected the complete 42,372-row SGCC dataset. Use --fixture for development.')
    run_id=('fixture-' if smoke else 'sgcc-')+datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    logs,results,plots,models=[ROOT/k/run_id for k in ('experiments','results','plots','models_v2')]
    for folder in (logs,results,plots,models):
        folder.mkdir(parents=True,exist_ok=False)
    outer,test=train_test_split(np.arange(len(y)),test_size=.2,stratify=y,random_state=42)
    train,val=train_test_split(outer,test_size=.2,stratify=y[outer],random_state=42)
    assert not (set(train)&set(val) or set(train)&set(test) or set(val)&set(test))
    write(logs/'config.json',cfg)
    np.savez(logs/'split.npz',train=train,validation=val,test=test)
    leading=np.argmax(~np.isnan(raw),axis=1)
    history=[]
    summary=dict(name=run_id,fixture=smoke,rows=[])
    for model in cfg['models']:
        for seed in cfg['seeds']:
            search=random.Random(seed)
            best=None
            for trial in range(cfg['trials']):
                params={k:search.choice(values) for k,values in cfg['search'].items()}
                for method in cfg['methods']:
                    if method=='mask' and model not in NEURAL and 'fill' in cfg['methods']:
                        continue
                    with tempfile.TemporaryDirectory(dir=logs) as tmp:
                        path=Path(tmp)
                        predict,conf,seconds=fit(method,model,seed,params,cfg,raw,y,dates,train,val,path)
                        pred=predict(val)
                        threshold,curve=choose(y[val],pred,cfg['objective'])
                        metrics=evaluate(y[val],pred,threshold,leading[val])
                        row=dict(model=model,seed=seed,trial=trial,method=method,params=params,seconds=seconds,**metrics)
                        with (logs/'search.jsonl').open('a') as file:
                            file.write(json.dumps(row)+'\n')
                        if best is None or metrics['ap']>best['ap']:
                            best=row
            # Refit only the validation winner using its exact seed and reselect on validation.
            folder=models/f'{model}-{seed}'
            folder.mkdir()
            predict,conf,seconds=fit(best['method'],model,seed,best['params'],cfg,raw,y,dates,train,val,folder)
            conf['training']={k:best[k] for k in ('method','model','params','seed')}
            validation=predict(val)
            threshold,curve=choose(y[val],validation,cfg['objective'])
            for split,ix in [('validation',val),('test',test)]:
                start=perf_counter()
                pred=predict(ix)
                infer=perf_counter()-start
                metrics=evaluate(y[ix],pred,threshold,leading[ix])
                rec=dict(model=model,seed=seed,split=split,method=best['method'],training_s=seconds,inference_s=infer,model_bytes=sum(p.stat().st_size for p in folder.iterdir()),**metrics)
                history.append(rec)
                np.savez(results/f'{model}-{seed}-{split}.npz',scores=pred,labels=y[ix])
                write(results/f'{model}-{seed}-{split}.json',rec)
            if 'curves' not in summary:
                summary.update(curve_model=f"{model} / seed {seed} / test curves",curves=curves(y[test],pred,curve))
                write(plots/'curves.json',summary['curves'])
                import matplotlib
                matplotlib.use('Agg')
                import matplotlib.pyplot as plt
                fig,axes=plt.subplots(1,3,figsize=(12,3.5),layout='constrained')
                for ax,(k,xy) in zip(axes,summary['curves'].items()):
                    ax.plot(*zip(*xy),color='#11733d')
                    xlabel,ylabel={'roc':('False positive rate','True positive rate'),'pr':('Recall','Precision'),'threshold':('Threshold',cfg['objective'].upper())}[k]
                    ax.set(xlabel=xlabel,ylabel=ylabel,title='Validation' if k=='threshold' else 'Test')
                fig.suptitle(('Development fixture · ' if smoke else 'SGCC · ')+model+' / '+str(seed))
                fig.savefig(plots/'curves.png')
                plt.close(fig)
            export(folder,conf,rec,('fixture' if smoke else 'V2')+f'-{model}-{seed}')
            print(model,seed,'development fixture' if smoke else 'SGCC','completed',flush=True)
    df=pd.DataFrame(history)
    for (model,split),group in df.groupby(['model','split']):
        out=dict(model=model,split=split,seeds=len(group))
        for name in group.select_dtypes(include='number').columns:
            if name!='seed' and group[name].notna().any():
                out[name]=float(group[name].mean())
                out[name+'_std']=float(group[name].std(ddof=0))
        summary['rows'].append(out)
    write(results/'summary.json',summary)
    print(results)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--csv')
    parser.add_argument('--fixture',action='store_true')
    parser.add_argument('--config',default=str(ROOT/'experiment_config.json'))
    for key in ['models','methods','seeds']:
        parser.add_argument('--'+key)
    parser.add_argument('--trials',type=int)
    run(parser.parse_args())
