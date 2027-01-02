"""Use the existing engine for every screening. Labels never enter its request."""
import csv
import hashlib
import io
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from model import parse_input

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = {"normal": ("A", "normal_consumer_1"), "alert": ("B", "theft_consumer_2"), "missed": ("C", "theft_consumer_1")}

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def demo(key):
    if not isinstance(key,str) or key not in SAMPLES:
        raise ValueError("Unknown sample.")
    letter, name = SAMPLES[key]
    with (ROOT / "samples" / "real" / (name + ".csv")).open(encoding="utf-8-sig") as f:
        headers, record = csv.reader(f)
    record[0] = "Sample " + letter
    out = io.StringIO()
    csv.writer(out).writerows([headers, record])
    return {"csv":out.getvalue()}

def fingerprint(values):
    return hashlib.sha256(json.dumps(values,allow_nan=False).encode()).hexdigest()

def prepare(item,dates):
    if not isinstance(item,dict):
        raise ValueError("Expected a consumer object.")
    sample=item.get("sample")
    if sample is not None:
        item=demo(sample)
    if "csv" in item and not isinstance(item["csv"],str):
        raise ValueError("Expected CSV text.")
    ref=item.get("consumer_id","Uploaded consumer")
    if not isinstance(ref,str) or len(ref)>120:
        raise ValueError("Use a consumer ID of up to 120 characters.")
    name,raw=parse_input(item,dates)
    name=name.strip()
    if not name or not name.isprintable() or name[0] in "=+@-":
        raise ValueError("Enter a valid consumer ID without formula prefixes.")
    observed=raw[np.isfinite(raw)]
    if not len(observed):
        raise ValueError("At least one observed reading is required.")
    if np.max(np.abs(observed))>1e12:
        raise ValueError("Reading outside supported numeric range.")
    return dict(consumer_id=name,readings=[float(v) if math.isfinite(v) else None for v in raw],
                average=float(observed.mean()),minimum=float(observed.min()),maximum=float(observed.max()),
                observed_days=len(observed),timesteps=len(raw),missing_days=len(raw)-len(observed),sample=sample)

def validate(data,dates):
    if 'csv' not in data:
        return [prepare(data,dates)]
    if not str(data.get("filename","upload.csv")).lower().endswith(".csv"):
        raise ValueError("Choose a CSV file.")
    src=data["csv"]
    if not isinstance(src,str) or len(src.encode())>2_000_000:
        raise ValueError("CSV must contain at most 2 MB of UTF-8 text.")
    reader=csv.reader(io.StringIO(src.lstrip('\ufeff')),strict=True)
    headers=next(reader,[])
    if len(set(headers))!=len(headers):
        raise ValueError("Duplicate CSV columns.")
    if set(headers)-{"CONS_NO","FLAG"}!=set(dates):
        raise ValueError("Date columns must match the template exactly.")
    rows=[]
    seen=set()
    for i,record in enumerate(reader,2):
        if i>201:
            raise ValueError("Upload up to 200 rows at once.")
        try:
            if len(record)!=len(headers):
                raise ValueError("Row length differs from the header.")
            row=dict(zip(headers,record))
            ref=row.get("CONS_NO","Uploaded consumer").strip()
            if ref in seen:
                raise ValueError("Duplicate consumer reference.")
            value=prepare(dict(consumer_id=ref,readings=[row[k] for k in dates]),dates)
            seen.add(ref)
        except ValueError as e:
            value={"error":str(e)}
        rows.append(dict(value,row=i))
    if not rows:
        raise ValueError("No consumer rows in file.")
    return rows

def predict(engine,item,version):
    info=prepare(item,engine.dates)
    result=engine.predict({"consumer_id":info['consumer_id'],"readings":info["readings"]})
    return dict(info,**{k:v for k,v in result.items() if k not in info},analysis_date=now(),model_version=version)


def simulate(engine,data,version):
    obj=prepare(data,engine.dates)
    days=int(data.get('days',30))
    factor=float(data.get('factor',1))
    mode=data.get('mode','scale')
    if not 1<=days<=len(engine.dates) or not 0<=factor<=3 or mode not in ('scale','zero','missing','recover'):
        raise ValueError("Invalid simulation controls.")
    values=obj["readings"].copy()
    for i in range(days):
        idx=i-days
        if mode=="missing":
            values[idx]=None
        elif values[idx] is not None:
            scale=0 if mode=="zero" else factor
            if mode=="recover":
                scale+=(1-factor)*i/max(1,days-1)
            values[idx]*=scale
    return dict(original=predict(engine,obj,version),changed=predict(engine,dict(consumer_id=obj['consumer_id'],readings=values),version))
