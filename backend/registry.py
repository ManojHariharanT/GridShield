"""Read-only trusted local bundles. No uploaded or remotely fetched model files."""
import hashlib
import json
import logging
import re
from contextlib import closing
from pathlib import Path
from model import Engine
from . import database as db, inference

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def validate(folder,meta):
    required={'inference_config.json','xgb_hybrid.json','GridShield_BiLSTM.h5' if meta['format']=='H5' else 'encoder.keras'}
    if not required.issubset(meta['files']):
        raise ValueError("Incomplete model manifest.")
    for name,checksum in meta['files'].items():
        p=folder/name
        if p.resolve().parent!=folder.resolve() or hashlib.sha256(p.read_bytes()).hexdigest()!=checksum:
            raise ValueError("Model checksum mismatch.")

class Registry:
    def __init__(self,root,path,engine=None):
        self.root,self.path=root,path
        self.baseline=read(Path(__file__).with_name('baseline.json'))
        self.active='V1'
        self.engine=None
        self.dates=[]
        self.reload(engine)

    def manifests(self):
        versions={}
        for file in [self.root/'model_registry.json',*self.root.glob('*/model_registry.json')]:
            try:
                meta=read(file)
                name=meta['version']
                if not re.fullmatch('[A-Za-z0-9._-]{1,50}',name) or (file.parent==self.root)!=(name=='V1') or file.parent.is_symlink() or name in versions:
                    continue
                versions[name]=(file.parent,meta)
            except (KeyError,OSError,ValueError,TypeError):
                continue
        return versions

    def load(self,name,engine=None):
        versions=self.manifests()
        if name not in versions:
            raise ValueError("No manifest for this model.")
        folder,meta=versions[name]
        validate(folder,meta)
        if engine is None:
            if meta['format']=='H5':
                engine=Engine(folder)
            else:
                from research.runtime import ExperimentalEngine
                engine=ExperimentalEngine(folder)
        if engine.dates!=self.dates or engine.threshold!=meta['threshold']:
            raise ValueError("Model schema or threshold mismatch.")
        probe=engine.predict({'readings':[1.0]*len(self.dates)})
        if not 0<=probe['score']<=1 or not probe['additivity_error']<1e-5:
            raise ValueError("Inference self-check failed.")
        return engine

    def reload(self,engine=None):
        self.engine=None
        try:
            self.dates=read(self.root/'inference_config.json')['date_columns']
            with closing(db.connect(self.path)) as con,con:
                active=db.one(con,"SELECT version_name FROM model_versions WHERE active=1")
                self.active=active['version_name'] if active else 'V1'
                for key,(folder,m) in self.manifests().items():
                    con.execute("INSERT OR IGNORE INTO model_versions VALUES(?,?,?,?,?,?)",
                      (key,folder.name,m['threshold'],json.dumps(m['metrics']),db.now(),key==self.active))
                self.engine=self.load(self.active,engine)
            print("Model ready:",self.active,flush=True)
        except Exception:
            logging.exception("Model unavailable. Inspect bundle and runtime.")

    def health(self):
        e=self.engine
        return dict(ready=e is not None,message='Model loaded' if e else 'Model unavailable',timesteps=len(self.dates),
            date_columns=self.dates,model_format=self.manifests().get(self.active,(None,{}))[1].get('format'),
            version=self.active,threshold=e.threshold if e else None)

    def activate(self,con,name,user):
        try:
            e=self.load(name)
        except Exception as exc:
            raise ValueError("Cannot activate. Check bundle integrity, runtime and input schema.") from exc
        folder,m=self.manifests()[name]
        con.execute("INSERT OR REPLACE INTO model_versions VALUES(?,?,?,?,?,1)",(name,folder.name,e.threshold,json.dumps(m['metrics']),db.now()))
        con.execute("UPDATE model_versions SET active=(version_name=?)",(name,))
        db.audit(con,user,'Model activated','model',name)
        con.commit()
        self.engine,self.active=e,name

    def info(self):
        path=inference.ROOT/'local_test_results.json'
        verification={'results':[]}
        if path.exists():
            try:
                checks=read(path)
                if len(checks)==10:
                    verification['results']=[{k:r[k] for k in ('consumer','difference','shap_error','passed','correct')} for r in checks]
            except (KeyError,TypeError,ValueError):
                pass
        runs=[]
        for path in sorted((inference.ROOT/'research'/'results').glob('*/summary.json'))[-25:]:
            try:
                run=read(path)
                if not run['fixture']:
                    runs.append(run)
            except (KeyError,ValueError):
                pass
        versions=[{k:v for k,v in meta.items() if k in ('version','metrics','format','threshold','training')} for _,meta in self.manifests().values()]
        e=self.engine
        return dict(baseline=self.baseline,active=self.active,versions=versions,verification=verification,runs=runs,
            global_rank=e.global_rank if e else [],global_n=e.global_n if e else 0,trees=e.best if e else None)
