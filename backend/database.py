"""One SQLite connection per operation. Callers own commit and rollback."""
import json
import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .inference import now, fingerprint

def connect(path):
    db=sqlite3.connect(path,timeout=15)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    return db

def migrate(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(path)) as db:
        version=db.execute('PRAGMA user_version').fetchone()[0]
        if version==0:
            db.executescript(Path(__file__).with_name("schema.sql").read_text())
        elif version!=1:
            raise ValueError("Unsupported database revision.")

def one(db,sql,args=()):
    r=db.execute(sql,args).fetchone()
    return dict(r) if r else None

def rows(db,sql,args=()):
    return [dict(r) for r in db.execute(sql,args)]

def audit(db,user,action,kind='',resource='',source=None):
    db.execute('INSERT INTO audit_logs(user_id,action,resource_type,resource_id,source,timestamp) VALUES (?,?,?,?,?,?)',
               (user,action,kind,str(resource),source,now()))

def retention(db):
    return int(one(db,"SELECT setting_value AS n FROM application_settings WHERE setting_name='retention'")['n'])

def expire(db):
    cutoff=(datetime.now(timezone.utc)-timedelta(days=retention(db))).isoformat(timespec='seconds')
    db.execute("""DELETE FROM consumption_readings WHERE analysis_id IN
     (SELECT a.id FROM analyses a JOIN consumers c ON c.id=a.consumer_id WHERE c.source='upload' AND a.analysis_date<?)""",(cutoff,))

def store(db,r,dates,user,retain):
    t=r['analysis_date']
    source='demo' if r['sample'] else 'upload'
    cid=db.execute("""INSERT INTO consumers(consumer_reference,source,created_at,updated_at) VALUES(?,?,?,?)
         ON CONFLICT(consumer_reference,source) DO UPDATE SET updated_at=excluded.updated_at RETURNING id""",
         (r['consumer_id'],source,t,t)).fetchone()[0]
    metadata={k:v for k,v in r.items() if k not in ('attributions','readings')}
    rid=db.execute("""INSERT INTO analyses(consumer_id,analysis_date,screening_score,threshold,prediction,observed_days,missing_days,average,model_version,created_by,metadata,digest)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(cid,t,r['score'],r['threshold'],r['flagged'],r['observed_days'],r['missing_days'],r['average'],r['model_version'],user,json.dumps(metadata,allow_nan=False),fingerprint(r['readings']))).lastrowid
    db.executemany("INSERT INTO explanations VALUES(?,?,?,?,?)",[(rid,x['name'],x['value'],x['shap'],r['shap_units']) for x in r['attributions']])
    if retain or source=='demo':
        db.executemany("INSERT INTO consumption_readings(analysis_id,reading_date,consumption,is_missing) VALUES(?,?,?,?)",((rid,d,v,v is None) for d,v in zip(dates,r['readings'],strict=True)))
    audit(db,user,"Analysis saved","analysis",rid,source)
    r["id"]=rid
    return rid

SUMMARY="""SELECT a.id,c.consumer_reference consumer_id,c.source,a.analysis_date,a.screening_score score,
 a.threshold,a.prediction flagged,a.observed_days,a.missing_days,a.observed_days+a.missing_days timesteps,
 a.average,a.model_version,i.status,i.id case_id,i.updated_at reviewed_at,u.username reviewer,
 EXISTS(SELECT 1 FROM consumption_readings v WHERE v.analysis_id=a.id) has_readings
 FROM analyses a JOIN consumers c ON a.consumer_id=c.id LEFT JOIN investigations i ON i.analysis_id=a.id
 LEFT JOIN users u ON i.assigned_to=u.id """

def summaries(db,source):
    return rows(db,SUMMARY+' WHERE c.source=? ORDER BY a.id DESC',(source,))

def readings(db,rid,dates):
    values=dict(db.execute("SELECT reading_date,consumption FROM consumption_readings WHERE analysis_id=?",(rid,)))
    return [values[d] for d in dates] if values else None

def history(db,cid):
    return rows(db,"""SELECT h.*,u.username actor,v.username reviewer FROM investigation_history h
        JOIN users u ON u.id=h.changed_by LEFT JOIN users v ON v.id=h.assigned_to
        WHERE investigation_id=? ORDER BY h.id DESC""",(cid,))

def detail(db,rid,dates):
    obj=one(db,SUMMARY+" WHERE a.id=?",(rid,))
    if not obj:
        raise LookupError("Analysis not found.")
    obj.update(json.loads(one(db,"SELECT metadata FROM analyses WHERE id=?",(rid,))['metadata']))
    obj['attributions']=rows(db,"SELECT feature_name name,feature_value value,contribution shap FROM explanations WHERE analysis_id=? ORDER BY abs(contribution) DESC,rowid",(rid,))
    obj['readings']=readings(db,rid,dates)
    obj['history']=history(db,obj['case_id'])
    return obj

def dashboard(db,source,dates):
    records=summaries(db,source)
    agg=dict(db.execute("""SELECT reading_date,avg(consumption) FROM consumption_readings WHERE analysis_id IN
     (SELECT max(a.id) FROM analyses a JOIN consumers c ON a.consumer_id=c.id WHERE c.source=?
      AND EXISTS(SELECT 1 FROM consumption_readings v WHERE v.analysis_id=a.id) GROUP BY c.id)
      GROUP BY reading_date""",(source,)))
    return dict(records=records,daily=[agg.get(d) for d in dates] if agg else [],
       activity=rows(db,"SELECT action,timestamp FROM audit_logs WHERE source=? ORDER BY id DESC LIMIT 5",(source,)),
       database='SQLite · connected',retention=retention(db))

def snapshots(path):
    return sorted((p.name for p in (path.parent/'backups').glob('*.sqlite3') if not p.is_symlink()),reverse=True)

def backup(path):
    root=path.parent/'backups'
    root.mkdir(exist_ok=True)
    file=root/(datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]+'.sqlite3')
    with closing(connect(path)) as src,closing(connect(file)) as dst:
        src.backup(dst)
        with dst:
            dst.execute('DELETE FROM sessions')
        verify(dst)
    return file.name

def verify(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0]!='ok' or db.execute("PRAGMA foreign_key_check").fetchone() or db.execute('PRAGMA user_version').fetchone()[0]!=1:
        raise ValueError('Database integrity or schema check failed.')
    if not one(db,"SELECT id FROM users WHERE role='Administrator' AND is_active=1"):
        raise ValueError("No active administrator in this snapshot.")

def restore(path,name):
    if name not in snapshots(path):
        raise ValueError("Unknown backup.")
    temp=path.with_name(uuid.uuid4().hex+'.tmp')
    try:
        with closing(connect(path.parent/'backups'/name)) as src,closing(connect(temp)) as dst:
            verify(src)
            src.backup(dst)
            with dst:
                dst.execute('DELETE FROM sessions')
                dst.execute("UPDATE model_versions SET active=(version_name='V1')")
                expire(dst)
                audit(dst,None,"Backup restored","snapshot",name)
            verify(dst)
        backup(path)
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
