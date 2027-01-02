"""Investigation transitions, reporting and model management."""
from datetime import date
from flask import g,request,abort
from . import auth, database as db, reports
from .inference import now

STATUSES=('Pending review','Under investigation','Meter issue identified','Confirmed irregularity','No irregularity found','Closed')

def update_case(data):
    auth.editor()
    con=g.db
    old=None
    t=now()
    if 'id' in data:
        old=db.one(con,'SELECT * FROM investigations WHERE id=?',(int(data['id']),))
        if not old:
            abort(404)
        if old['revision']!=int(data['revision']):
            abort(409,"Case changed. Reload before editing.")
    rid=old['analysis_id'] if old else int(data['analysis_id'])
    r=db.one(con,db.SUMMARY+' WHERE a.id=?',(rid,))
    if not r:
        abort(404)
    if not r['flagged']:
        abort(400,'Only flagged records enter this queue.')
    status=data.get('status',STATUSES[0])
    if status not in STATUSES:
        abort(400,'Choose a valid case status.')
    reviewer=int(data['assigned_to']) if data.get('assigned_to') else None
    if reviewer and not db.one(con,"SELECT id FROM users WHERE id=? AND role!='Viewer' AND is_active=1",(reviewer,)):
        abort(400,'Choose an active reviewer.')
    notes,outcome,evidence,inspection=[data.get(k,'').strip() for k in ('notes','outcome','evidence','inspection_date')]
    if inspection:
        inspection=date.fromisoformat(inspection).isoformat()
    if len(notes)>2000 or len(outcome)>500 or len(evidence)>240:
        abort(400,'Notes, outcome or evidence reference too long.')
    if status=='Closed' and not outcome:
        abort(400,'Record an outcome before closing.')
    values=(reviewer,status,notes,outcome,evidence,inspection,t)
    if old:
        cid=old['id']
        con.execute("""UPDATE investigations SET assigned_to=?,status=?,notes=?,outcome=?,evidence=?,inspection_date=?,updated_at=?,revision=revision+1 WHERE id=?""",(*values,cid))
    else:
        cid=con.execute("""INSERT INTO investigations(assigned_to,status,notes,outcome,evidence,inspection_date,updated_at,analysis_id,created_at) VALUES(?,?,?,?,?,?,?,?,?)""",(*values,rid,t)).lastrowid
    con.execute("""INSERT INTO investigation_history(investigation_id,previous_status,new_status,changed_by,changed_at,notes,outcome,evidence,assigned_to,inspection_date)
      VALUES(?,?,?,?,?,?,?,?,?,?)""",(cid,old['status'] if old else None,status,g.uid,t,notes,outcome,evidence,reviewer,inspection))
    db.audit(con,g.uid,'Case · '+status,'case',cid,r['source'])
    return dict(id=cid)

def register(app,registry):
    @app.route('/api/investigations',methods=['GET','POST'])
    def investigations():
        if request.method=='POST':
            return update_case(g.data)
        source=request.args.get('source','upload')
        cases=db.rows(g.db,"""SELECT i.*,a.screening_score score,c.consumer_reference consumer_id,u.username reviewer FROM investigations i
            JOIN analyses a ON a.id=i.analysis_id JOIN consumers c ON c.id=a.consumer_id LEFT JOIN users u ON u.id=i.assigned_to
            WHERE c.source=? ORDER BY (i.status='Closed'),score DESC""",(source,))
        return dict(cases=cases,reviewers=db.rows(g.db,"SELECT id,username FROM users WHERE role!='Viewer' AND is_active=1"))
    @app.get('/api/investigations/<int:cid>')
    def case_history(cid):
        return dict(history=db.history(g.db,cid))
    @app.post('/api/reports')
    def report():
        if g.data.get('kind') not in ('performance','verification','individual'):
            auth.editor()
        if 'item' in g.data:
            auth.editor()
        return reports.create(g.db,g.data,g.uid,registry)
    @app.get('/api/performance')
    def performance():
        return registry.info()
    @app.post('/api/models/activate')
    def activate():
        auth.admin()
        if g.data.get('approve') is not True:
            abort(400,"Explicit administrator approval required.")
        registry.activate(g.db,g.data.get('version'),g.uid)
        return registry.health()
