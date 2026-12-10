"""OFFLINE held-out evaluation: reads answer key only from private source ZIP.
DO NOT import this module into backend, bundle to Lambda or expose as an API.
Usage: python -m scripts.evaluate_ch031 '/path/to/original_complete_zip'
"""
import collections,csv,io,json,sys,zipfile
from pathlib import Path
from backend.dv360_data import catalog,assessment

if len(sys.argv)!=2:raise SystemExit('Usage: python -m scripts.evaluate_ch031 ORIGINAL_PRIVATE_DATASET_ZIP')
with zipfile.ZipFile(sys.argv[1]) as z:
    truth=next(n for n in z.namelist() if n.endswith('_answer_key/daily_line_item_truth.csv'))
    records=list(csv.DictReader(io.StringIO(z.read(truth).decode('utf-8'))))
# Ground truth records MUST NOT enter the runtime catalog/AI/API.
stats=collections.Counter();mismatch=[];per=collections.defaultdict(lambda:collections.Counter())
for row in records:
    ds=row['dataset_id'];a=assessment(catalog().get(ds),row['line_item_id'],row['date']);correct=True
    expect_q=row['quadrant'][:2] if row['quadrant'].startswith('Q') else None
    if a['quadrant']==expect_q:stats['quadrant_correct']+=1;per[ds]['quadrant_correct']+=1
    else:correct=False
    if (a['pace_status']=='UNDER' and row['pacing_status']=='Under') or (a['pace_status']=='OVER' and row['pacing_status'].startswith('Over')) or (a['pace_status']=='ON_TRACK' and row['pacing_status']=='On track'):
        stats['pace_correct']+=1
    if (a['performance_status']=='GOOD' and row['performance_status']=='Good') or (a['performance_status']=='LOW' and row['performance_status']=='Low'):
        stats['kpi_correct']+=1
    vflag=str(row['viewability_breach']).lower()=='true';iflag=str(row['ivt_breach']).lower()=='true';bflag=str(row['brand_unsafe_breach']).lower()=='true';dq=str(row['data_quality_flag']).lower()=='true'
    issues='; '.join(a['guardrails']['issues']).lower()
    if ('viewability' in issues)==vflag:stats['viewability_flag_correct']+=1
    if ('ivt' in issues)==iflag:stats['ivt_flag_correct']+=1
    if ('brand-unsafe' in issues)==bflag:stats['brand_flag_correct']+=1
    if (a['quality']['status']!='VALID')==dq:stats['data_quality_flag_correct']+=1
    if not correct and len(mismatch)<14:mismatch.append({'dataset_id':ds,'line':row['line_item_id'],'date':row['date'],'expected_quadrant':expect_q,'actual_quadrant':a['quadrant'],'truth_pace':row['pacing_pct'],'actual_pace':a['pacing']})
    stats['total']+=1;per[ds]['total']+=1
N=stats['total'];result={'holdout_records':N,'metrics':{k:{'correct':stats[k],'total':N,'accuracy':round(stats[k]/N,5)} for k in ['quadrant_correct','pace_correct','kpi_correct','viewability_flag_correct','ivt_flag_correct','brand_flag_correct','data_quality_flag_correct']},'sample_mismatches':mismatch,'per_dataset':{ds:dict(v) for ds,v in per.items()},'honesty':'Evaluation labels were loaded only by this separate script; never by the runtime API.'}
print(json.dumps(result,indent=2))
