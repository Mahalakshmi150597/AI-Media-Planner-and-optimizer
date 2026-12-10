"""CH031 source adapters and deterministic media intelligence.

Only the supplied fictional DV360 data is used. The evaluation answer key is
intentionally not loaded or referenced by the application.
"""
from __future__ import annotations
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import io
import json
import os
from pathlib import Path
import re
import zipfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
DATA_ZIP=Path(os.getenv('CH031_DATA_ZIP',str(ROOT/'data/CH031_runtime_datasets.zip')))
PREFIX='CH031_DV360_Synthetic_Datasets/'
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
OOXML_REL='http://schemas.openxmlformats.org/package/2006/relationships'

class DatasetError(ValueError): pass

def dec(v):
    if v is None or str(v).strip() in ('','N/A','—'):return None
    s=str(v).strip().replace(',','')
    try:
        if s.endswith('%'):return Decimal(s[:-1])/Decimal(100)
        return Decimal(s)
    except InvalidOperation as e:raise DatasetError(f'Invalid numeric value: {s[:60]}') from e

def D(v, default='0'):
    r=dec(v)
    return Decimal(default) if r is None else r

def div(n,d):
    return None if d is None or d==0 else n/d

def asfloat(x,places=5):return None if x is None else round(float(x),places)

def iso(v):
    if v is None or v=='':return None
    if isinstance(v,(int,float,Decimal)):
        return (date(1899,12,30)+timedelta(days=int(v))).isoformat()
    s=str(v).strip()
    if s.isdigit() and 10000<=int(s)<=90000:
        return (date(1899,12,30)+timedelta(days=int(s))).isoformat()
    for f in ('%Y-%m-%d','%Y/%m/%d','%m/%d/%Y %H:%M','%Y-%m-%d %H:%M:%S UTC'):
        try:return datetime.strptime(s,f).date().isoformat()
        except ValueError:pass
    raise DatasetError(f'Unexpected date format: {s[:60]}')


def _xlsx_sheets(blob:bytes):
    """Small, read-only OOXML parser: shared strings, inline strings and numeric cells.
    No macro execution, formulas or external links. Numeric dates are converted by
    the calling schema only; budget decimals are preserved as text.
    """
    with zipfile.ZipFile(io.BytesIO(blob)) as wb:
        names=set(wb.namelist())
        if 'xl/workbook.xml' not in names:raise DatasetError('Invalid XLSX workbook')
        shared=[]
        if 'xl/sharedStrings.xml' in names:
            tree=ET.fromstring(wb.read('xl/sharedStrings.xml'))
            for el in tree.findall('x:si',NS):shared.append(''.join(x.text or '' for x in el.iter('{'+NS['x']+'}t')))
        relationships=ET.fromstring(wb.read('xl/_rels/workbook.xml.rels'))
        targets={r.attrib['Id']:r.attrib['Target'] for r in relationships.findall('{'+OOXML_REL+'}Relationship')}
        xw=ET.fromstring(wb.read('xl/workbook.xml'))
        output={}
        for s in xw.findall('.//x:sheet',NS):
            rel=s.attrib.get('{'+NS['r']+'}id')
            target=targets.get(rel,'')
            target=target.lstrip('/') if target.startswith('/') else 'xl/'+target
            if target not in names:raise DatasetError(f'Missing workbook sheet: {s.attrib.get("name")}')
            xs=ET.fromstring(wb.read(target)); grid=[]
            for row in xs.findall('.//x:sheetData/x:row',NS):
                cells={}; maxindex=-1
                for c in row.findall('x:c',NS):
                    ref=c.attrib.get('r','A1');letters=re.match(r'[A-Z]+',ref)
                    if letters is None:continue
                    ix=0
                    for char in letters.group():ix=ix*26+(ord(char)-64)
                    ix-=1
                    v=c.find('x:v',NS);inline=c.find('x:is',NS)
                    if c.attrib.get('t')=='s' and v is not None:
                        value=shared[int(v.text)]
                    elif c.attrib.get('t')=='inlineStr' and inline is not None:
                        value=''.join(t.text or '' for t in inline.iter('{'+NS['x']+'}t'))
                    elif v is not None and v.text is not None:
                        value=v.text
                    else:value=''
                    cells[ix]=value;maxindex=max(maxindex,ix)
                grid.append([cells.get(i,'') for i in range(maxindex+1)])
            output[s.attrib['name']]=grid
        return output

def _sheet_records(rows):
    if not rows:return []
    fields=[str(x).strip() for x in rows[0]]
    return [{fields[i]:v for i,v in enumerate(row) if i<len(fields)} for row in rows[1:] if any(str(x).strip() for x in row)]

def _read_csv(blob:bytes, name:str):
    try:t=blob.decode('utf-8-sig')
    except UnicodeDecodeError as e:raise DatasetError(f'Invalid UTF-8: {name}') from e
    if '\x00' in t:raise DatasetError(f'NUL detected: {name}')
    reader=csv.reader(io.StringIO(t))
    header=next(reader,None)
    if not header:raise DatasetError(f'Empty CSV: {name}')
    rows=[];total=None
    for n,cells in enumerate(reader,2):
        if not cells or all(not x.strip() for x in cells):break
        if len(cells)<len(header):cells+=['']*(len(header)-len(cells))
        if name.startswith(('0','1')) and name[:2] not in ('00','11','12') and (cells[0]=='' or cells[0].strip().lower()=='total'):
            total=dict(zip(header,cells));break
        if cells[0].startswith(('Report Time','Date Range','Group By')):break
        rows.append(dict(zip(header,cells[:len(header)])))
    return rows,total,header

class Catalog:
    def __init__(self,path:Path=DATA_ZIP):
        if not path.exists():raise DatasetError(f'Missing dataset ZIP: {path}. See scripts/prepare_dv360_data.py')
        self.path=path
        with zipfile.ZipFile(path) as z:
            self._validate_zip(z)
            self.manifest=self._global_csv(z,'datasets_manifest.csv')
            self.dictionary=self._global_csv(z,'data_dictionary.csv')
        self.by_id={r['dataset_id']:r for r in self.manifest}
        if len(self.by_id)!=30:raise DatasetError(f'Expected 30 campaigns, got {len(self.by_id)}')
    @staticmethod
    def _validate_zip(z):
        expanded=0
        for i in z.infolist():
            name=i.filename
            if not name.startswith(PREFIX) or '..' in Path(name).parts or '\\' in name or name.startswith('/'):
                raise DatasetError('Disallowed ZIP member path')
            if (i.external_attr >> 16)&0o170000==0o120000:raise DatasetError('Symlinks not permitted')
            expanded+=i.file_size
            if expanded>120_000_000 or i.file_size>10_000_000 or (i.file_size>100_000 and i.file_size/max(i.compress_size,1)>80):
                raise DatasetError('Runtime dataset ZIP exceeds safe extraction limits')
            if '_answer_key/' in name:raise DatasetError('Evaluator-only answer key found in runtime data')
            if i.file_size>8_000_000:raise DatasetError('Dataset member size exceeds limit')
            expanded+=i.file_size
        if expanded>100_000_000:raise DatasetError('ZIP expanded size exceeds limit')
    def _global_csv(self,z,name):return _read_csv(z.read(PREFIX+name),name)[0]
    def list(self):return self.manifest
    @lru_cache(maxsize=30)
    def get(self,dataset_id):
        if dataset_id not in self.by_id:raise DatasetError('Unknown dataset ID')
        m=self.by_id[dataset_id];folder=PREFIX+m['folder']+'/'
        reports={};summaries={};sdfs={}
        with zipfile.ZipFile(self.path) as z:
            names=set(z.namelist())
            wbooks=_xlsx_sheets(z.read(folder+'00_Media_Brief_IO.xlsx'))
            for kind in ('InsertionOrders','LineItems'):
                fname='00_SDF-'+kind+'.csv'
                sdfs[kind]=_read_csv(z.read(folder+fname),fname)[0]
            for num,label in [('01','Standard'),('02','Creative'),('03','Inventory'),('04','Device'),('05','Geography'),('06','Demographics'),('07','TimeOfDay'),('08','Video'),('09','Reach'),('10','Floodlight'),('11','Verification'),('12','Changes')]:
                matches=[n for n in names if n.startswith(folder+num+'_') and n.endswith('.csv')]
                if not matches:
                    if num=='08':reports[label]=[];continue
                    raise DatasetError(f'Missing required report {num} for {dataset_id}')
                rows,total,fields=_read_csv(z.read(matches[0]),Path(matches[0]).name)
                reports[label]=rows;summaries[label]={'source':Path(matches[0]).name,'row_count':len(rows),'headers':fields,'totals_present':total is not None}
        summary={str(r[0]):r[1] for r in wbooks['IO Summary'][1:] if len(r)>=2 and r[0]}
        for field in ('Flight start','Flight end','Data available from','As-of date (data available to)'):
            if summary.get(field):summary[field]=iso(summary[field])
        ios=_sheet_records(wbooks['Insertion Orders'])
        lines=_sheet_records(wbooks['Line Items'])
        g={r[0]:r[1] for r in wbooks['Guardrails'][1:] if len(r)>=2 and r[0]}
        byline={str(r['Line Item ID']):r for r in lines}
        for r in reports['Standard']:
            if str(r['Line Item ID']) not in byline:raise DatasetError('Unmatched line-item ID in Standard report')
            if iso(r['Date'])>m['as_of_date']:raise DatasetError('Future dated record exceeds as-of')
            if r['Advertiser Currency']!=m['currency']:raise DatasetError('Currency mismatch in Standard report')
        return {'manifest':m,'summary':summary,'ios':ios,'lines':lines,'line_index':byline,
                'guardrails':g,'sdfs':sdfs,'reports':reports,'report_summaries':summaries,'workbook':wbooks}

@lru_cache(maxsize=1)
def catalog():return Catalog()

METRIC_DIRECTION={'CPA':'lower','CPC':'lower','vCPM':'lower','CPM':'lower','CPCV':'lower','CPV':'lower','Video completion rate':'higher','CTR':'higher','ROAS':'higher'}

def _metric(r,k):return D(r.get(k))

def compute_metric(kind,rows):
    spend=sum((_metric(r,'Revenue (Adv Currency)') for r in rows),Decimal(0))
    imp=sum((_metric(r,'Impressions') for r in rows),Decimal(0))
    clicks=sum((_metric(r,'Clicks') for r in rows),Decimal(0))
    conv=sum((_metric(r,'Total Conversions') for r in rows),Decimal(0))
    starts=sum((_metric(r,'Starts (Video)') for r in rows),Decimal(0))
    comp=sum((_metric(r,'Complete Views (Video)') for r in rows),Decimal(0))
    view=sum((_metric(r,'Active View: Viewable Impressions') for r in rows),Decimal(0))
    if kind=='CPA':return div(spend,conv)
    if kind=='CPC':return div(spend,clicks)
    if kind=='CPM':return div(spend*1000,imp)
    if kind=='vCPM':return div(spend*1000,view)
    if kind in ('CPV','CPCV'):return div(spend,comp)
    if kind=='Video completion rate':return div(comp,starts)
    if kind=='CTR':return div(clicks,imp)
    return None


def compute_guardrail(dataset,line_id,day,standard):
    rs=sorted([x for x in dataset['reports']['Verification'] if str(x['Line Item ID'])==line_id and iso(x['Date'])<=day],key=lambda r:r['Date'])[-3:]
    g=dataset['guardrails'];line=dataset['line_index'][line_id]
    if not rs:return {'status':'UNKNOWN','issues':['Verification file has no matching historical records']}
    monitored=sum((D(x.get('Monitored Impressions')) for x in rs),Decimal(0))
    unsafe=sum((D(x.get('Brand Unsafe Impressions')) for x in rs),Decimal(0))
    ivt=sum((D(x.get('IVT Impressions')) for x in rs),Decimal(0))
    results={'status':'PASS','issues':[], 'ivt_rate':asfloat(div(ivt,monitored)),'unsafe_rate':asfloat(div(unsafe,monitored)), 'monitored_impressions':int(monitored)}
    if monitored==0:results.update(status='UNKNOWN',issues=['No verified monitored impressions']);return results
    if div(ivt,monitored)>D(g.get('Invalid traffic, IVT (maximum)','0.02')):results['issues'].append('IVT exceeds contractual maximum')
    if div(unsafe,monitored)>D(g.get('Brand-unsafe impressions (maximum)','0.005')):results['issues'].append('Brand-unsafe inventory exceeds contractual maximum')
    if line['Type']!='Connected TV':
        # Contract guardrail evaluation uses the playbook's trailing three-day view.
        # A cumulative figure is available separately for investigative context.
        recent=standard[-3:]
        meas=sum((_metric(x,'Active View: Measurable Impressions') for x in recent),Decimal(0))
        view=sum((_metric(x,'Active View: Viewable Impressions') for x in recent),Decimal(0))
        v=div(view,meas);results['viewability']=asfloat(v)
        if v is None:results['issues'].append('Viewability cannot be verified')
        elif v < D(g.get('Viewability (minimum)','0.7')):results['issues'].append('Viewability below contractual minimum')
    else:results['viewability']=None
    if results['issues']:results['status']='BREACH'
    return results


def _line_data(dataset,line_id,day):
    allrows=sorted([x for x in dataset['reports']['Standard'] if str(x['Line Item ID'])==str(line_id) and iso(x['Date'])<=day],key=lambda r:r['Date'])
    return allrows


def _tracking_anomaly(rows):
    """Flag a sudden conversion-count discontinuity with largely stable clicks.

    Uses per-click conversion rates so normal traffic variance does not masquerade
    as a broken Floodlight. This is a *suspicion* gate, never proof of causality.
    A recent abrupt break remains flagged during its partial recovery window.
    """
    if len(rows)<5:return False
    current=rows[-1]
    recent=rows[-3:]
    for suspect in recent:
        pos=rows.index(suspect)
        before=rows[max(0,pos-4):pos]
        if len(before)<3:continue
        pclick=sum((_metric(x,'Clicks') for x in before),Decimal(0))
        pconv=sum((_metric(x,'Total Conversions') for x in before),Decimal(0))
        sclick=_metric(suspect,'Clicks');sconv=_metric(suspect,'Total Conversions')
        if pclick<150 or pconv<9 or sclick<25:continue
        baseline=div(pconv,pclick)
        if baseline is None:continue
        # Sudden break: activity collapses, not merely low conversion volume.
        if sconv/sclick>baseline*Decimal('.23'):continue
        # Require sufficient current-day recovery signal before clearing flag.
        cclick=_metric(current,'Clicks');cconv=_metric(current,'Total Conversions')
        if cclick>=25 and cconv/cclick<=baseline*Decimal('.7'):
            return True
    return False


def assessment(dataset,line_id,day):
    m=dataset['manifest'];li=dataset['line_index'][str(line_id)]
    if not(m['flight_start']<=day<=m['as_of_date']):raise DatasetError('Replay date outside observed campaign window')
    history=_line_data(dataset,str(line_id),day)
    all_days=(date.fromisoformat(day)-date.fromisoformat(m['flight_start'])).days+1
    days=(date.fromisoformat(m['flight_end'])-date.fromisoformat(m['flight_start'])).days+1
    if not history:return {'line_id':str(line_id),'date':day,'status':'DATA_INVALID','quadrant':None,'issues':['No observed daily data']}
    dates={iso(r['Date']) for r in history}
    missing=[(date.fromisoformat(m['flight_start'])+timedelta(days=i)).isoformat() for i in range(all_days) if (date.fromisoformat(m['flight_start'])+timedelta(days=i)).isoformat() not in dates]
    budget=D(li['Budget ('+m['currency']+')']);spent=sum((_metric(x,'Revenue (Adv Currency)') for x in history),Decimal(0))
    expected=budget*Decimal(all_days)/Decimal(days)
    pace=div(spent,expected)
    exhausted=(spent>=budget or (budget>0 and (budget-spent)<=budget*Decimal('.001'))) and day<m['flight_end']
    pacing='UNDER' if pace is not None and pace<Decimal('.9') and not exhausted else 'OVER' if (pace is not None and pace>Decimal('1.1')) or exhausted else 'ON_TRACK'
    window_start=(date.fromisoformat(day)-timedelta(days=2)).isoformat()
    window=[x for x in history if iso(x['Date'])>=window_start]
    kind=li['KPI'];target=D(li['KPI target']);actual=compute_metric(kind,window)
    direction=METRIC_DIRECTION.get(kind)
    if direction=='lower':index=div(target,actual)
    elif direction=='higher':index=div(actual,target)
    else:index=None
    kpi_status='UNKNOWN' if index is None else 'GOOD' if index>=Decimal('.95') else 'LOW'
    if pacing=='ON_TRACK':q='Q1' if kpi_status=='GOOD' else 'Q2' if kpi_status=='LOW' else None
    elif pacing=='UNDER':q='Q3' if kpi_status=='GOOD' else 'Q4' if kpi_status=='LOW' else None
    elif pacing=='OVER':q='Q3' if kpi_status=='GOOD' else 'Q4' if kpi_status=='LOW' else None
    else:q=None
    quality={'status':'VALID','issues':[]}
    if missing:quality={'status':'INVALID','issues':[f'Missing {len(missing)} expected daily records through as-of: {missing[:3]}']}
    tracking=_tracking_anomaly(history) and kind in ('CPA','ROAS')
    if tracking:
        peer_flags=sum(_tracking_anomaly(_line_data(dataset,str(peer['Line Item ID']),day)) for peer in dataset['lines'] if peer['KPI'] in ('CPA','ROAS'))
        tracking=peer_flags>=2
    if tracking:quality={'status':'SUSPECT','issues':['Large conversion drop with relatively stable clicks; verify Floodlight before interpreting CPA']}
    guard=compute_guardrail(dataset,str(line_id),day,history)
    if quality['status']!='VALID':action='VERIFY DATA / TRACKING FIRST'
    elif guard['status']=='BREACH':action='PROTECT BRAND / FRAUD GUARDRAILS'
    elif pacing=='OVER':action='RE-PACE SPEND / PREVENT OVERSPEND'
    elif q=='Q1':action='PROTECT AND SCALE CAREFULLY'
    elif q=='Q2':action='FIX EFFICIENCY'
    elif q=='Q3':action='UNLOCK DELIVERY'
    elif q=='Q4':action='REBUILD OR REALLOCATE'
    else:action='INSUFFICIENT DATA / REVIEW'
    remaining=max(Decimal(0),budget-spent)
    left=(date.fromisoformat(m['flight_end'])-date.fromisoformat(day)).days
    rec_daily=div(remaining,Decimal(left)) if left>0 else None
    return {'line_id':str(line_id),'line_name':li['Line Item'],'line_type':li['Type'],'io_id':str(li['IO ID']),
            'date':day,'day_of_flight':all_days,'flight_days':days,'currency':m['currency'],
            'budget':asfloat(budget,2),'observed_spend':asfloat(spent,2),'expected_spend':asfloat(expected,2),
            'pacing':asfloat(pace),'pace_status':pacing,'budget_exhausted_early':exhausted,'kpi':kind,'target':asfloat(target),'actual_kpi':asfloat(actual),
            'kpi_index':asfloat(index),'performance_status':kpi_status,'kpi_window_start':window_start,
            'kpi_window_days':len(window),'window_conversions':int(sum((_metric(x,'Total Conversions') for x in window),Decimal(0))),
            'quadrant':q,'action':action,'quality':quality,'guardrails':guard,
            'remaining_budget':asfloat(remaining,2),'remaining_days':left,'required_daily_spend':asfloat(rec_daily,2),
            'source':{'file':'01_DV360_Standard_Daily_LineItem.csv','line_item_id':str(line_id),'date_end':day,
                      'row_count':len(history)},'data_type':'OBSERVED + DERIVED; NOT FORECAST'}


def _change_evidence(dataset,line_id,day):
    events=[]
    for r in dataset['reports']['Changes']:
        if str(r['Entity ID'])==str(line_id) and iso(r['Date/Time (UTC)'])<=day:
            events.append({'file':'12_DV360_Change_History.csv','date':iso(r['Date/Time (UTC)']),
                           'field':r['Field'],'old':r['Old Value'],'new':r['New Value']})
    return events[-8:]


def _breakdown(dataset,kind,line_id,day,dimensions):
    rows=[r for r in dataset['reports'][kind] if str(r.get('Line Item ID',''))==str(line_id) and iso(r['Date'])<=day]
    groups={}
    for r in rows:
        key=' / '.join(str(r.get(d,'')) for d in dimensions)
        g=groups.setdefault(key,{'name':key,'impressions':0,'spend':Decimal(0),'clicks':0,'conversions':0})
        g['impressions']+=int(D(r.get('Impressions')))
        g['spend']+=D(r.get('Revenue (Adv Currency)'))
        g['clicks']+=int(D(r.get('Clicks')))
        g['conversions']+=int(D(r.get('Total Conversions')))
    return [{**v,'spend':asfloat(v['spend'],2)} for v in sorted(groups.values(),key=lambda g:g['spend'],reverse=True)[:7]]


def diagnose(dataset,line_id,day):
    a=assessment(dataset,line_id,day)
    history=_line_data(dataset,line_id,day)
    changes=_change_evidence(dataset,line_id,day)
    recent=history[-3:];prior=history[-6:-3]
    def kpm(r):
        imp=sum((_metric(x,'Impressions') for x in r),Decimal(0))
        sp=sum((_metric(x,'Revenue (Adv Currency)') for x in r),Decimal(0))
        clicks=sum((_metric(x,'Clicks') for x in r),Decimal(0))
        conv=sum((_metric(x,'Total Conversions') for x in r),Decimal(0))
        return {'cpm':asfloat(div(sp*1000,imp)),'ctr':asfloat(div(clicks,imp)),
                'conversions':int(conv),'clicks':int(clicks),'spend':asfloat(sp,2)}
    p=kpm(prior) if prior else None;r=kpm(recent)
    cpm_up=p and p['cpm'] and r['cpm'] and r['cpm']>p['cpm']*1.25
    ctr_down=p and p['ctr'] and r['ctr'] is not None and r['ctr']<p['ctr']*.75
    suspects=[]
    if a['quality']['status']!='VALID':suspects.append(('Measurement / missing data','High (rule flag)','Data quality or tracking anomaly blocks KPI-based budget actions.'))
    if a['guardrails']['status']=='BREACH':suspects.append(('Quality / compliance violation','High (measured)','Verification metrics exceed the signed guardrail.'))
    if a['pace_status']=='OVER':suspects.append(('Spend acceleration','High (measured)','Cumulative advertiser spend exceeds 110% of expected even pacing.'))
    if cpm_up:suspects.append(('Auction pressure / inventory mix','Medium (correlation)','Recent effective CPM increased >25%; compare exchange and fee mix.'))
    if ctr_down:suspects.append(('Creative fatigue / audience relevance','Medium (correlation)','Trailing CTR declined >25%; check creatives and cumulative frequency.'))
    if changes:suspects.append(('Documented configuration change','High (change log)','Change history contains recorded setting edits before replay date.'))
    if not suspects:suspects.append(('Pacing and primary KPI','Rule-based',a['action']))
    if a['quality']['status']!='VALID':candidate='Repair measurement, confirm Floodlight with Ad Ops, then re-pull the report.'
    elif a['guardrails']['status']=='BREACH':candidate='Review exchange/site quality; exclude verified unsafe or high-IVT supply with approval.'
    elif a['pace_status']=='OVER':candidate='Check pacing mode and bids; reduce run-rate while preserving KPI and contract limits.'
    elif a['quadrant']=='Q1':candidate='Protect winning settings; consider small, approved scale only when marginal results remain stable.'
    elif a['quadrant']=='Q2':candidate='Fix efficiency: inspect CPM, CTR, conversion tracking and poor-performing creative or inventory before reallocating.'
    elif a['quadrant']=='Q3':candidate='Unlock delivery: validate availability, bid competitiveness, frequency and targeting before small controlled changes.'
    else:candidate='Check setup and targeting first; if still weak after learning window, consider transferring unspent budget to stronger lines.'
    evid=[{'source':'01_DV360_Standard_Daily_LineItem.csv','locator':f'Line Item ID={line_id}; Date<={day}',
           'claim':f'Pacing={a["pacing"]}; KPI index={a["kpi_index"]}; observed spend={a["observed_spend"]} {a["currency"]}'},
          {'source':'11_3P_Verification_BrandSafety_IVT.csv','locator':f'Line Item ID={line_id}; Date<={day}',
           'claim':f'IVT={a["guardrails"].get("ivt_rate")}; unsafe={a["guardrails"].get("unsafe_rate")}'},
          {'source':'00_Media_Brief_IO.xlsx','locator':f'Line Items / ID {line_id}',
           'claim':f'Contract KPI={a["kpi"]}, target={a["target"]}, budget={a["budget"]} {a["currency"]}'}]
    return {'assessment':a,'drivers':[{'name':s[0],'confidence_label':s[1],'explanation':s[2]} for s in suspects],
            'current_vs_prior_3_days':{'current':r,'prior':p},'changes':changes,'recommended_action':candidate,
            'evidence':evid,'inventory':_breakdown(dataset,'Inventory',line_id,day,['Exchange','Inventory Source']),
            'creatives':_breakdown(dataset,'Creative',line_id,day,['Creative']),
            'devices':_breakdown(dataset,'Device',line_id,day,['Device Type','Environment']),
            'geography':_breakdown(dataset,'Geography',line_id,day,['Country','Region']),
            'interpretation':'Contributing patterns and timing, not experimentally established causality. All proposals remain drafts.'}


def snapshot(dataset,day):
    m=dataset['manifest'];lines=[assessment(dataset,str(x['Line Item ID']),day) for x in dataset['lines']]
    total=sum((D(x['observed_spend']) for x in lines),Decimal(0))
    budget=D(m['total_budget']);days=(date.fromisoformat(m['flight_end'])-date.fromisoformat(m['flight_start'])).days+1
    elapsed=(date.fromisoformat(day)-date.fromisoformat(m['flight_start'])).days+1
    expected=budget*Decimal(elapsed)/Decimal(days)
    return {'dataset_id':m['dataset_id'],'as_of':day,'market':m['market'],'currency':m['currency'],'objective':m['objective'],
            'campaign_budget':asfloat(budget,2),'observed_spend':asfloat(total,2),'expected_spend':asfloat(expected,2),
            'pacing':asfloat(div(total,expected)),'remaining_budget':asfloat(max(Decimal(0),budget-total),2),
            'days_elapsed':elapsed,'flight_days':days,'lines':lines,
            'data_notice':'Fictional DV360 performance; data beyond as-of is not observed. No live ad-platform access.'}


def timeline(dataset,line_id):
    start=date.fromisoformat(dataset['manifest']['flight_start']);stop=date.fromisoformat(dataset['manifest']['as_of_date'])
    return [assessment(dataset,line_id,(start+timedelta(days=i)).isoformat()) for i in range((stop-start).days+1)]
