"""Run the local API on the original labelled sample set; no retraining."""
import csv, json, argparse, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def request(url,payload=None):
    req=urllib.request.Request(url,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=300) as r: return json.load(r)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--url',default='http://127.0.0.1:8000');parser.add_argument('--demo',action='store_true',help='Only one normal and one flagged sample');args=parser.parse_args()
    health=request(args.url+'/api/health'); assert health['ready'],health
    data=ROOT/'samples'/'real'; results=[]
    for row in csv.DictReader((data/'expected_results.csv').open(encoding='utf-8')):
        if args.demo and row['Consumer'] not in ['normal_consumer_1','theft_consumer_2']: continue
        r=request(args.url+'/api/predict',{'csv':(data/(row['Consumer']+'.csv')).read_text(encoding='utf-8')})
        expected=float(row['Model_Score']);delta=abs(r['score']-expected)
        passed=delta<1e-5 and r['flagged']==(row['Expected_Result']=='Flagged') and r['additivity_error']<1e-5
        result={'consumer':row['Consumer'],'expected':expected,'actual':r['score'],'difference':delta,'flagged':r['flagged'],'shap_error':r['additivity_error'],'passed':passed};results.append(result)
        result['label']=row['Actual_Label']
        result['correct']=r['flagged']==(result['label']=='theft')
        print(row['Consumer'],format(result['actual'],'.2%'),'alert' if r['flagged'] else 'no alert', 'match' if result['correct'] else 'label mismatch',flush=True)
    if len(results)!=(2 if args.demo else 10): raise RuntimeError('Incomplete test set')
    print(sum(r['correct'] for r in results),'of',len(results),'match the dataset labels')
    print(f"{sum(r['passed'] for r in results)}/{len(results)} passed the score, decision and explanation checks")
    (ROOT/('demo_results.json' if args.demo else 'local_test_results.json')).write_text(json.dumps(results,indent=2))
    raise SystemExit(0 if results and all(r['passed'] for r in results) else 1)
