import csv
import io
import json
import secrets
import shutil
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from backend import database as db, inference
from backend.registry import Registry
from model import Engine
from tests.support import installation
import pymupdf

class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine=Engine('models')

    def setUp(self):
        ctx=installation(self.engine)
        self.app,self.setup=ctx.__enter__()
        self.addCleanup(ctx.__exit__,None,None,None)
        self.c=self.app.test_client()
        self.h=self.c.get('/api/health').json
        self.assertTrue(self.h['ready'])
        self.assertEqual(self.h['threshold'],self.engine.threshold)
        r=self.c.post('/api/setup',json=self.setup)
        self.assertEqual(r.status_code,200)
        self.csrf={'X-CSRF-Token':r.json['csrf']}

    def post(self,path,obj,expected=200):
        r=self.c.post('/api/'+path,json=obj,headers=self.csrf)
        self.assertEqual(r.status_code,expected,(path,r.data[:250]))
        return r.json if r.is_json and 'Content-Disposition' not in r.headers else r.data

    def sample(self,name='alert'):
        return self.post('bulk',dict(items=[dict(sample=name)],save=True))['results'][0]

    def test_expiry_and_retention(self):
        from flask import g
        a=self.post('bulk',dict(items=[{'consumer_id':'retain','readings':[1]*1034}],save=True,retain=True))['results'][0]
        with self.app.test_request_context('/api/me'):
            self.app.preprocess_request()
            with g.db:
                g.db.execute("UPDATE analyses SET analysis_date='2014-01-01'")
                g.db.execute("UPDATE sessions SET expires=1")
        self.assertIsNone(self.c.get('/api/me').json['user'])
        self.post('predict',{'sample':'normal'},401)
        self.post('login',self.setup)
        self.assertIsNone(self.c.get('/api/analyses/'+str(a['id'])).json['readings'])

    def test_auth(self):
        self.post('setup',self.setup,409)
        self.assertEqual(self.c.post('/api/bulk',json={}).status_code,403)
        self.assertEqual(self.c.post('/api/login',json={},headers={'Origin':'https://untrusted.invalid'}).status_code,403)
        self.assertEqual(self.c.get('/api/health',headers={'Host':'untrusted.invalid'}).status_code,400)
        self.post('logout',{})
        self.assertEqual(self.c.get('/api/users').status_code,401)
        self.post('predict',{},401)
        for i in range(6):
            self.post('login',dict(username='Review Team',password='incorrect'),401)
        self.post('login',self.setup,429)

    def test_permissions(self):
        rid=self.sample()['id']
        for role in ('Viewer','Electricity Officer'):
            user=dict(username=role,email=role.replace(' ','')+'@example.test',role=role,password=secrets.token_urlsafe())
            self.post('users',user)
            with self.app.test_client() as client:
                r=client.post('/api/login',json=user)
                hdr={'X-CSRF-Token':r.json['csrf']}
                for path in ('users','settings','models/activate'):
                    self.assertEqual(client.post('/api/'+path,json={},headers=hdr).status_code,403)
                self.assertEqual(client.get('/api/dashboard').status_code,200)
                self.assertEqual(client.post('/api/predict',json={'sample':'normal'},headers=hdr).status_code,403 if role=='Viewer' else 200)
                if role=='Viewer':
                    for path in ('investigations','bulk','simulate'):
                        self.assertEqual(client.post('/api/'+path,json={},headers=hdr).status_code,403)
                self.assertEqual(client.delete('/api/analyses/'+str(rid),json={},headers=hdr).status_code,403)
        self.post('users',dict(id=1,role='Viewer'),400)

    def test_input(self):
        txt=inference.demo('missed')['csv']
        a=self.post('validate',{'csv':txt})['rows'][0]
        self.assertEqual(a['observed_days'],847)
        self.assertEqual(a['missing_days'],187)
        self.assertEqual(a['readings'][:175],[None]*175)
        for src in [txt.replace('2014/1/1','2014/1/2',1),txt.replace('2014/1/1','2014/2/30',1),'',txt.splitlines()[0]]:
            self.post('validate',{'csv':src},400)
        self.post('validate',{'csv':txt,'filename':'invalid.exe'},400)
        for rd in ([],[None]*1034,[False]*1034,['not numeric']*1034,['Infinity']*1034):
            self.post('predict',{'readings':rd},400)
        self.post('validate',{'csv':'x'*3000000},413)
        self.assertEqual(self.c.post('/api/validate',data=b'abc').status_code,415)
        self.assertEqual(self.c.get('/models/inference_config.json').status_code,404)
        self.assertEqual(self.c.get('/api/missing').status_code,404)
        self.assertEqual(self.c.post('/api/validate',data=b'{',content_type='application/json').status_code,400)
        self.assertEqual(self.c.get('/api/template').status_code,200)

    def test_bulk_and_history(self):
        txt=inference.demo('normal')['csv']
        mixed=txt+txt.splitlines()[1]+'\nshort,2\n'
        checked=self.post('validate',{'csv':mixed})['rows']
        self.assertEqual([bool(x.get('error')) for x in checked],[False,True,True])
        self.post('bulk',{'items':[checked[0]]*2},400)
        self.post('bulk',{'items':[{}]*21},400)
        self.post('bulk',{'items':[checked[0],{}],'save':True},400)
        self.assertEqual(self.c.get('/api/dashboard').json['records'],[])
        first=self.post('bulk',dict(items=[checked[0],{'sample':'alert'}],save=True))['results']
        a,b=first
        self.assertFalse(a['flagged'])
        self.assertTrue(b['flagged'])
        self.assertLess(a['additivity_error'],1e-5)
        self.assertEqual(len(self.c.get('/api/consumers?source=demo').json['records']),1)
        self.assertIsNone(self.c.get('/api/analyses/'+str(a['id'])).json['readings'])
        r=self.post('bulk',dict(items=[checked[0]],save=True,retain=True))['results'][0]
        self.assertEqual(self.c.get('/api/analyses/'+str(r['id'])).json['readings'],checked[0]['readings'])
        dash=self.c.get('/api/dashboard').json
        self.assertEqual(len(dash['records']),2)
        self.assertEqual(dash['daily'],checked[0]['readings'])
        self.assertEqual(self.c.delete('/api/analyses/'+str(r['id']),headers=self.csrf,json={}).status_code,200)
        self.assertEqual(len(self.c.get('/api/dashboard').json['records']),1)

    def test_case_and_exports(self):
        b=self.sample()
        self.post('investigations',dict(analysis_id=self.sample('normal')['id']),400)
        case=self.post('investigations',dict(analysis_id=b['id']))['id']
        self.post('investigations',dict(analysis_id=b['id']),409)
        self.post('investigations',dict(id=case,revision=1,status='Closed'),400)
        update=dict(id=case,revision=1,status='Closed',assigned_to=1,notes='Checked',outcome='No issue',evidence='R-3',inspection_date='2026-06-12')
        self.post('investigations',update)
        self.post('investigations',update,409)
        hist=self.c.get('/api/investigations/'+str(case)).json['history']
        self.assertEqual(len(hist),2)
        self.assertEqual(hist[0]['outcome'],'No issue')
        for kind in ('individual','bulk','monthly','history','performance','investigations','verification'):
            for fmt in ('pdf','csv','json'):
                payload=dict(kind=kind,id=b['id'],consumer_id=b['consumer_id'],month=b['analysis_date'][:7],source='demo',format=fmt)
                if kind=='verification' and not Path('local_test_results.json').exists():
                    self.post('reports',payload,404)
                    continue
                blob=self.post('reports',payload)
                if fmt=='pdf':
                    with pymupdf.open(stream=blob,filetype='pdf') as doc:
                        self.assertIn('GridShield',doc[0].get_text())
                        self.assertGreater(len(doc[0].get_text()),100)
                        for page in doc:
                            for rect in page.get_text("blocks"):
                                self.assertGreaterEqual(rect[0],0)
                                self.assertLessEqual(rect[2],page.rect.width)
                                self.assertLessEqual(rect[3],page.rect.height)
                        if __import__('os').environ.get("GRID_REVIEW")=="1":
                            Path('.tools/review').mkdir(parents=True,exist_ok=True)
                            doc[0].get_pixmap(matrix=pymupdf.Matrix(.75,.75)).save('.tools/review/'+kind+'.png')
                if fmt=='json':
                    self.assertIn('report_id',json.loads(blob))
                if fmt=='csv':
                    self.assertGreater(len(list(csv.reader(io.StringIO(blob.decode('utf-8-sig'))))),1)

    def test_backup_and_restore(self):
        self.post('settings',dict(action='retention',days=0),400)
        self.post('settings',dict(action='retention',days=7))
        name=self.post('settings',dict(action='backup'))['backups'][0]
        self.sample()
        self.post('settings',dict(action='restore',file=name,password='invalid'),403)
        self.post('settings',dict(action='restore',file=name,password=self.setup['password']))
        self.assertIsNone(self.c.get('/api/me').json['user'])
        self.post('login',self.setup)
        self.assertEqual(self.c.get('/api/dashboard?source=demo').json['records'],[])

    def test_simulation(self):
        for mode in ['zero','recover','missing','scale']:
            r=self.post('simulate',dict(sample='missed',days=50,factor=1.6,mode=mode))
            self.assertNotEqual(r['original']['readings'],r['changed']['readings'])
            self.assertLess(r['changed']['additivity_error'],1e-5)
        self.assertEqual(self.c.get('/api/dashboard?source=demo').json['records'],[])
        self.post('simulate',dict(sample='alert',days=-1),400)

    def test_registry(self):
        self.post('models/activate',{'version':'unknown','approve':True},400)
        self.post('models/activate',{'version':'V1'},400)
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'models'
            shutil.copytree('models',root,ignore=shutil.ignore_patterns('*/'))
            path=Path(t)/'registry.db'
            db.migrate(path)
            reg=Registry(root,path,self.engine)
            with closing(db.connect(path)) as con:
                candidate=root/'candidate'
                candidate.mkdir()
                manifest=json.loads((root/'model_registry.json').read_text())
                for n in manifest['files']:
                    shutil.copyfile(root/n,candidate/n)
                manifest['version']='candidate'
                (candidate/'model_registry.json').write_text(json.dumps(manifest))
                reg.activate(con,'candidate',None)
                self.assertEqual(reg.active,'candidate')
                reg.activate(con,'V1',None)
                (candidate/'inference_config.json').write_text('{}')
                with self.assertRaises(ValueError):
                    reg.activate(con,'candidate',None)
                self.assertEqual(reg.active,'V1')
