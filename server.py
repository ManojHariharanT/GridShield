"""GridShield 2.0 local API."""
import argparse
import csv
import io
import json
import os
import secrets
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from flask import Flask, request, g, abort, send_from_directory, Response, jsonify
from werkzeug.exceptions import HTTPException
from backend import database as db, auth, inference
from backend.inference import ROOT, now

def create_app(path=None,models=None,code=None,engine=None):
    from backend.registry import Registry
    from backend.workflows import register
    app=Flask(__name__,static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=3_000_000,TRUSTED_HOSTS=['127.0.0.1','localhost','[::1]'])
    path=Path(path or os.getenv('GRIDSHIELD_DB',ROOT/'instance'/'gridshield.sqlite3')).resolve()
    db.migrate(path)
    registry=Registry(Path(models or ROOT/'models'),path,engine)
    code=code or secrets.token_urlsafe(12)
    with closing(db.connect(path)) as con:
        if not db.one(con,"SELECT id FROM users LIMIT 1"):
            print("First administrator setup code (local only):",code,flush=True)
    gate=threading.RLock()
    @app.before_request
    def prepare():
        if not request.path.startswith(('/api/','/demo/')):
            return
        if request.method not in ('GET','HEAD'):
            origin=request.headers.get("Origin")
            if origin and origin!=request.host_url.rstrip('/') or request.headers.get("Sec-Fetch-Site")=="cross-site":
                abort(403,"Cross-origin request rejected.")
            if not request.is_json:
                abort(415,"Send JSON with Content-Type application/json.")
            g.data=request.get_json()
            if not isinstance(g.data,dict):
                abort(400,"Expected a JSON object.")
        else:
            g.data={}
        gate.acquire()
        g.locked=True
        g.db=db.connect(path)
        with g.db:
            db.expire(g.db)
        auth.identify(g.db)
        if request.path not in ('/api/health','/api/template','/api/me','/api/login','/api/setup'):
            auth.require()
            if request.method not in ('GET','HEAD'):
                auth.csrf_check()
    @app.after_request
    def finish(resp):
        if getattr(g,'db',None) and not g.get('closed'):
            if resp.status_code<400 or resp.status_code==401:
                g.db.commit()
            else:
                g.db.rollback()
        resp.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
            'Referrer-Policy':'no-referrer','X-Frame-Options':'DENY',
            'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        app.logger.info(json.dumps(dict(method=request.method,route=str(request.url_rule),status=resp.status_code,user=g.get('uid'))))
        return resp
    @app.teardown_request
    def cleanup(exc):
        if g.pop('locked',False):
            try:
                g.db.close()
            finally:
                gate.release()
    @app.errorhandler(Exception)
    def error(e):
        if isinstance(e,HTTPException):
            return jsonify(error=e.description),e.code
        if isinstance(e,sqlite3.IntegrityError):
            return jsonify(error="Duplicate or conflicting record."),409
        if isinstance(e,(ValueError,csv.Error)):
            return jsonify(error=str(e)[:250]),400
        if isinstance(e,(KeyError,TypeError,AttributeError,OverflowError)):
            return jsonify(error="Check the request fields and data types."),400
        if isinstance(e,LookupError):
            return jsonify(error="Record not found."),404
        app.logger.exception('Operation failed')
        return jsonify(error="Operation failed. Check the local terminal."),500
    @app.get('/')
    def home():
        return send_from_directory(ROOT,'index.html')
    @app.get('/<name>')
    def static_file(name):
        if name not in {'index.html','styles.css','ui.js','app.js','office.js','graphs.js','energy.js','reference.js'}:
            abort(404)
        return send_from_directory(ROOT,name,mimetype='text/javascript' if name.endswith('.js') else None)
    @app.get('/assets/<name>')
    def assets(name):
        return send_from_directory(ROOT/'assets',name,mimetype='text/javascript' if name.endswith('.js') else None)
    @app.get('/api/me')
    def me():
        return auth.me()
    @app.post('/api/setup')
    def setup():
        return auth.authenticate(g.data,code)
    @app.post('/api/login')
    def login():
        return auth.authenticate(g.data)
    @app.post('/api/logout')
    def logout():
        g.db.execute('DELETE FROM sessions WHERE token=?',(g.token,))
        db.audit(g.db,g.uid,'Signed out')
        resp=jsonify(ok=True)
        resp.delete_cookie('grid_session')
        return resp
    @app.route('/api/users',methods=['GET','POST'])
    def accounts():
        return auth.accounts(g.data)
    @app.get('/api/health')
    def health():
        return registry.health()
    @app.get('/api/template')
    def template():
        out=io.StringIO()
        csv.writer(out).writerows([['CONS_NO']+registry.dates,['example']+['']*len(registry.dates)])
        return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=meter_template.csv'})
    @app.get('/demo/<key>')
    def example(key):
        auth.editor()
        return inference.demo(key)
    @app.post('/api/validate')
    def validate():
        auth.editor()
        return dict(rows=inference.validate(g.data,registry.dates))
    @app.post('/api/predict')
    @app.post('/api/simulate')
    @app.post('/api/bulk')
    def analyse():
        auth.editor()
        obj=g.data
        e=registry.engine
        if e is None:
            abort(503,'Model unavailable. Check Settings.')
        if request.path=='/api/simulate':
            return inference.simulate(e,obj,registry.active)
        if request.path=='/api/predict':
            if 'csv' in obj:
                valid=inference.validate(obj,e.dates)
                if len(valid)!=1 or 'error' in valid[0]:
                    raise ValueError(valid[0].get('error','Upload exactly one consumer row.'))
            return inference.predict(e,obj,registry.active)
        items=obj.get('items')
        if not isinstance(items,list) or not 1<=len(items)<=20:
            raise ValueError("Use batches of 1 to 20 consumers.")
        prepared=[inference.prepare(row,e.dates) for row in items]
        if len({r['consumer_id'] for r in prepared})!=len(items):
            raise ValueError('Duplicate references in batch.')
        results=[inference.predict(e,r,registry.active) for r in prepared]
        if obj.get('save') is True:
            for r in results:
                db.store(g.db,r,e.dates,g.uid,obj.get('retain') is True)
        return dict(results=results)
    @app.get('/api/dashboard')
    def dashboard():
        return db.dashboard(g.db,request.args.get('source','upload'),registry.dates)
    @app.get('/api/consumers')
    def consumers():
        return dict(records=db.summaries(g.db,request.args.get('source','upload')))
    @app.route('/api/analyses/<int:rid>',methods=['GET','DELETE'])
    def analysis(rid):
        r=db.detail(g.db,rid,registry.dates)
        if request.method=='GET':
            return r
        auth.admin()
        g.db.execute('DELETE FROM analyses WHERE id=?',(rid,))
        g.db.execute('DELETE FROM consumers WHERE NOT EXISTS(SELECT 1 FROM analyses WHERE consumer_id=consumers.id)')
        db.audit(g.db,g.uid,'Analysis deleted','analysis',rid,r['source'])
        return dict(ok=True)
    @app.route('/api/settings',methods=['GET','POST'])
    def settings():
        auth.admin()
        if request.method=='POST':
            action=g.data.get('action')
            if action=='retention':
                n=int(g.data['days'])
                if not 1<=n<=3650:
                    raise ValueError('Choose 1 to 3650 days.')
                g.db.execute("UPDATE application_settings SET setting_value=?,updated_at=? WHERE setting_name='retention'",(str(n),now()))
                db.expire(g.db)
            elif action=='backup':
                db.backup(path)
            elif action=='restore':
                if not auth.check_password_hash(db.one(g.db,"SELECT password_hash FROM users WHERE id=?",(g.uid,))['password_hash'],g.data.get('password','')):
                    abort(403,'Re-enter your current administrator password.')
                g.db.close()
                g.closed=True
                db.restore(path,g.data['file'])
                registry.reload()
                return dict(ok=True)
            else:
                abort(400)
            db.audit(g.db,g.uid,action,'settings')
        return dict(backups=db.snapshots(path),retention=db.retention(g.db),bytes=path.stat().st_size,
            audit=db.rows(g.db,"SELECT a.*,u.username FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 100"))
    register(app,registry)
    return app

if __name__=='__main__':
    from waitress import create_server
    parser=argparse.ArgumentParser()
    parser.add_argument('--models',type=Path,default=ROOT/'models')
    parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--container',action='store_true')
    args=parser.parse_args()
    print('GridShield 2.0 | Loading model and checking database...',flush=True)
    app=create_app(models=args.models)
    try:
        http=create_server(app,host='0.0.0.0' if args.container else '127.0.0.1',port=args.port,max_request_body_size=3_100_000,threads=4)
    except OSError as e:
        raise SystemExit(f'Port {args.port} unavailable. Stop the other server or use --port 8001. {e}')
    url=f'http://127.0.0.1:{args.port}'
    print('GridShield:',url,flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(url)
    http.run()
