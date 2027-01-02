"""Generate reports from trusted database records or fresh engine output."""
import csv
import io
import json
from datetime import datetime
from uuid import uuid4
from html import escape
from flask import Response,abort
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.graphics.shapes import Drawing,Line,Rect,String,Circle
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,TableStyle,LongTable
from . import database as db
from .inference import now,predict,fingerprint

TITLES={'individual':'Consumer screening','bulk':'Bulk consumer analysis','monthly':'Monthly screening','investigations':'Investigation summary','history':'Consumer history','performance':'Model performance','verification':'Model verification'}
FOREST=colors.HexColor('#103D2B')
GREEN=colors.HexColor('#11733d')
MINT=colors.HexColor('#edf8ee')
INK=colors.HexColor('#14291e')
AMBER=colors.HexColor('#d97706')
RED=colors.HexColor('#b02525')

def collect(con,data,registry):
    kind=data['kind']
    source=data.get('source','upload')
    if kind=='individual':
        if 'item' in data:
            r=predict(registry.engine,data['item'],registry.active)
            r['source']='demo' if r['sample'] else 'upload'
        else:
            r=db.detail(con,int(data['id']),registry.dates)
            if r['readings'] is None and data.get('readings') is not None:
                if fingerprint(data['readings'])!=db.one(con,'SELECT digest FROM analyses WHERE id=?',(r['id'],))['digest']:
                    abort(400,'Readings do not match this analysis.')
                r['readings']=data['readings']
        return [r],r['source']
    if kind in ('performance','verification'):
        details=registry.info()
        if kind=='performance':
            return [dict(metric=k,value=v) for k,v in details['baseline']['metrics'].items()],'Historical research · V1'
        return details['verification']['results'],'V1 software checks'
    items=db.summaries(con,source)
    if kind=='monthly':
        month=datetime.strptime(data['month'],'%Y-%m').strftime('%Y-%m')
        items=[r for r in items if r['analysis_date'].startswith(month)]
        source+=' / '+month
    if kind=='history':
        items=[r for r in items if r['consumer_id']==data['consumer_id']]
    if kind=='investigations':
        items=[r for r in items if r['case_id']]
        for r in items:
            r.update(db.one(con,"SELECT notes,outcome,evidence,inspection_date FROM investigations WHERE id=?",(r["case_id"],)))
    if kind=='bulk' and 'ids' in data:
        chosen=set(map(int,data['ids']))
        items=[x for x in items if x['id'] in chosen]
    return items,source

def create(con,data,user,registry):
    kind=data.get('kind')
    fmt=data.get('format')
    if kind not in TITLES or fmt not in ('csv','pdf','json'):
        abort(400,'Choose a supported report and format.')
    records,source=collect(con,data,registry)
    if not records:
        abort(404,'No matching records for this report.')
    uid='GS-'+uuid4().hex[:12].upper()
    doc=dict(report_id=uid,title=TITLES[kind],source=source,generated=now(),records=records)
    if fmt=='pdf':
        body=pdf(doc,kind,registry.dates)
    elif fmt=='json':
        body=json.dumps(doc,allow_nan=False,ensure_ascii=False,indent=2).encode()
    else:
        out=io.StringIO()
        writer=csv.writer(out)
        keys=[k for k in records[0] if k not in ('readings','global_rank')]
        writer.writerow(['report_id']+keys)
        for r in records:
            values=[json.dumps(r[k]) if isinstance(r[k],(list,dict)) else str(r[k] if r[k]!=None else '') for k in keys]
            writer.writerow([uid]+["'"+x if x.lstrip().startswith(('=','+','-','@')) else x for x in values])
        body=out.getvalue().encode('utf-8-sig')
    db.audit(con,user,'Generated '+kind+' report','report',uid,data.get('source') if kind not in ('performance','verification') else None)
    return Response(body,mimetype={'pdf':'application/pdf','json':'application/json','csv':'text/csv'}[fmt],
        headers={'Content-Disposition':f'attachment; filename="{uid}.{fmt}"'})

def chart(values,dates):
    d=Drawing(490,118)
    d.add(Rect(0,16,490,94,fillColor=MINT,strokeColor=None))
    hi=max(v for v in values if v is not None)
    lo=min(0,min(v for v in values if v is not None))
    def label(x,y,t):
        d.add(String(x,y,str(t),fontSize=8,fillColor=FOREST))
    label(3,98,f'{hi:.2f}')
    label(3,19,f'{lo:.2f}')
    label(40,3,dates[0]);label(438,3,dates[-1])
    label(163,3,'Observed readings   /   amber marks gaps')
    last=None
    for i,v in enumerate(values):
        x=40+i*445/(len(values)-1)
        if v is None:
            d.add(Line(x,16,x,22,strokeColor=AMBER,strokeWidth=.6))
            last=None
        else:
            y=23+80*(v-lo)/max(hi-lo,1e-9)
            if last:
                d.add(Line(*last,x,y,strokeColor=GREEN,strokeWidth=.7))
            else:
                d.add(Circle(x,y,1,fillColor=GREEN,strokeColor=None))
            last=(x,y)
    return d

def pdf(doc,kind,dates):
    buf=io.BytesIO()
    page=SimpleDocTemplate(buf,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=82,bottomMargin=67,title=doc['title'])
    story=[]
    def p(t,size=10,bold=False,color=INK):
        return Paragraph(escape(str(t)),ParagraphStyle('text',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.38,textColor=color,spaceAfter=5,splitLongWords=True))
    def header(c,_):
        c.saveState()
        c.setFillColor(FOREST);c.rect(0,780,596,63,fill=1,stroke=0)
        c.setStrokeColor(colors.HexColor('#a3e635'));c.setLineWidth(1.7)
        path=c.beginPath();path.moveTo(43,822)
        for x,y in [(55,826),(67,822),(66,808),(55,798),(44,808),(43,822)]:
            path.lineTo(x,y)
        c.drawPath(path);c.lines([(59,821,51,811),(51,811,59,811),(59,811,52,803)])
        c.setFillColor(colors.white);c.setFont('Helvetica-Bold',18);c.drawString(78,806,'GridShield')
        c.setFont('Helvetica',9);c.drawRightString(552,812,doc['report_id']);c.drawRightString(552,799,doc['generated'][:16].replace('T',' ')+' UTC')
        c.setFillColor(FOREST);c.setFont('Helvetica',8);c.drawString(43,35,'Research prototype   /   Screening supports human review. A score cannot establish theft.')
        c.drawRightString(552,35,'Page '+str(c.getPageNumber()));c.restoreState()
    def grid(labels,rows,widths):
        mat=[[p(v,9,True,colors.white) for v in labels]]+[[p(v,9) for v in row] for row in rows]
        t=LongTable(mat,colWidths=widths,repeatRows=1,splitInRow=1)
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),FOREST),('ROWBACKGROUNDS',(0,1),(-1,-1),[MINT,colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7)]))
        story.extend([t,Spacer(1,12)])
    rows=doc['records']
    story.extend([p(doc['title'],22,True,FOREST),p(doc['source']+'   /   '+str(len(rows))+' record(s)',10,False,GREEN),Spacer(1,9)])
    if kind=='individual':
        r=rows[0];flag=r['flagged']
        story.extend([p(r['consumer_id'],15,True),p(f"{r['analysis_date'][:19].replace('T',' ')} UTC   /   Model {r['model_version']}"),
            p(f"{r['score']:.2%}   |   "+('Review recommended' if flag else 'No alert'),18,True,RED if flag else GREEN),
            p(f"Review threshold {r['threshold']:.4%}    /    Observed {r['observed_days']}    /    Missing {r['missing_days']}    /    Mean {r['average']:.2f}")])
        if r['missing_days']:
            story.append(p('Some readings are unavailable. Review the gaps before relying on this result.',10,True,colors.HexColor('#884609')))
        story.append(chart(r['readings'],dates) if r['readings'] else p('Readings were not retained or have expired. No chart is available.'))
        story.extend([Spacer(1,10),p('Main influences on the score',13,True,FOREST)])
        grid(['Factor','Influence','SHAP (log-odds)'],[(a['name'].replace('_',' '),'Raised' if a['shap']>0 else 'Lowered' if a['shap']<0 else 'Neutral',f"{a['shap']:+.4f}") for a in r['attributions'][:5]],[240,115,140])
        story.extend([p('Recommended action',13,True,FOREST),p('Review missing readings, meter condition, billing history and changes in use before arranging an inspection.' if flag else 'Continue routine monitoring. Review independent warning signs even when the score is low.'),p('This screening score is uncalibrated. Model influences do not establish physical causes.',9)])
    elif kind=='performance':
        grid(['Test metric','Reported result'],[(r['metric'],r['value']) for r in rows],[310,185])
    elif kind=='verification':
        story.append(p(f"{sum(x['passed'] for x in rows)} consistency checks passed. {sum(x['correct'] for x in rows)} predictions match dataset labels."))
        grid(['Sample','Score error','SHAP error','Pass','Label match'],[(r['consumer'],f"{r['difference']:.2e}",f"{r['shap_error']:.2e}",r['passed'],r['correct']) for r in rows],[145,95,95,65,95])
    elif kind=='investigations':
        grid(['Consumer','Reviewer','Status','Outcome','Inspection'],[(r['consumer_id'],r['reviewer'] or 'Unassigned',r['status'],r['outcome'] or 'Pending',r['inspection_date'] or '-') for r in rows],[105,85,105,120,80])
    else:
        story.append(p(f"Review recommended for {sum(x['flagged'] for x in rows)} of {len(rows)} screenings."))
        grid(['Consumer','Date (UTC)','Model','Score','Decision','Missing'],[(r['consumer_id'],r['analysis_date'][:10],r['model_version'],f"{r['score']:.2%}",'Review' if r['flagged'] else 'No alert',r['missing_days']) for r in rows],[125,85,75,65,85,60])
    page.build(story,onFirstPage=header,onLaterPages=header)
    return buf.getvalue()
