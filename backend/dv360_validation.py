"""Source contract and per-grain reconciliation for the fictional CH031 pack."""
from collections import defaultdict
from decimal import Decimal
from datetime import date,timedelta
from .dv360_data import D,iso

BREAKDOWNS=('Creative','Inventory','Device','Geography','Demographics')


def validate(dataset):
    m=dataset['manifest'];cc=m['currency']
    checks=[]
    def emit(name,ok,detail,severity='critical'):
        checks.append({'check':name,'passed':bool(ok),'severity':severity,'detail':str(detail)[:260]})
    ios=dataset['ios'];lines=dataset['lines']
    budget=D(m['total_budget'])
    ios_budget=sum((D(x['Budget ('+cc+')']) for x in ios),Decimal(0))
    line_budget=sum((D(x['Budget ('+cc+')']) for x in lines),Decimal(0))
    emit('signed campaign = IO budget',budget==ios_budget,f'{budget} {cc} vs {ios_budget} {cc}')
    emit('signed campaign = line budgets',budget==line_budget,f'{budget} {cc} vs {line_budget} {cc}')
    valid_io={str(x['IO ID']) for x in ios}
    valid_lines={str(x['Line Item ID']) for x in lines}
    emit('line-to-IO foreign keys',all(str(x['IO ID']) in valid_io for x in lines),f'{len(lines)} lines in {len(ios)} IOs')
    std=dataset['reports']['Standard']
    bykey={};duplicate=[];bad_dates=[]
    for row in std:
        key=(iso(row['Date']),str(row['Line Item ID']))
        if key in bykey:duplicate.append(key)
        bykey[key]=row
        if not(m['flight_start']<=key[0]<=m['as_of_date']):bad_dates.append(key)
    emit('standard daily grain uniqueness',len(duplicate)==0,f'{len(std)} rows; duplicates: {len(duplicate)}')
    emit('source date window',not bad_dates,f'{len(bad_dates)} out-of-range rows')
    start=date.fromisoformat(m['flight_start']);asof=date.fromisoformat(m['as_of_date'])
    expected={(start+timedelta(days=i)).isoformat() for i in range((asof-start).days+1)}
    missing=[(d,l) for l in valid_lines for d in expected if (d,l) not in bykey]
    emit('no missing daily line records',len(missing)==0,f'{len(missing)} missing date/line keys')
    emit('all daily IDs belong to signed IO',all(k[1] in valid_lines for k in bykey),f'{len(bykey)} stable IDs joined')
    emit('single original advertiser currency',all(row.get('Advertiser Currency')==cc for row in std),f'{cc} original currency')
    # Each detailed breakdown is a separate slice. Never combine those tables.
    for name in BREAKDOWNS:
        agg=defaultdict(lambda:{'imp':0,'spend':Decimal(0),'clicks':0})
        for row in dataset['reports'][name]:
            k=(iso(row['Date']),str(row['Line Item ID']))
            agg[k]['imp']+=int(D(row.get('Impressions')))
            agg[k]['clicks']+=int(D(row.get('Clicks')))
            agg[k]['spend']+=D(row.get('Revenue (Adv Currency)'))
        bad=[]
        for k,r in bykey.items():
            b=agg.get(k)
            if b is None:bad.append(k);continue
            if b['imp']!=int(D(r['Impressions'])):bad.append(k);continue
            if b['clicks']!=int(D(r['Clicks'])):bad.append(k);continue
            difference=abs(b['spend']-D(r['Revenue (Adv Currency)']))
            if difference>max(Decimal('.10'),D(r['Revenue (Adv Currency)'])*Decimal('.0002')):bad.append(k)
        emit(f'{name} independent breakdown reconciliation',not bad,
             f'{len(agg)} report keys; {len(bad)} mismatch(es); revenue rounding tolerance 0.02% or 0.10 {cc}',
             'warning')
    # Floodlight: main configured activity (from SDF) is reconciled, secondary not added.
    main={str(x['Line Item Id']):str(x['Conversion Floodlight Activity Ids']).split(';')[0].strip() for x in dataset['sdfs']['LineItems']}
    flood=defaultdict(Decimal)
    for r in dataset['reports']['Floodlight']:
        if r.get('Floodlight Activity ID')==main.get(str(r['Line Item ID'])):
            flood[(iso(r['Date']),str(r['Line Item ID']))]+=D(r.get('Total Conversions'))
    discrepancies=[k for k,v in bykey.items() if abs(flood.get(k,Decimal(0))-D(v.get('Total Conversions')))>Decimal('.5')]
    emit('main Floodlight only (secondary excluded)',not discrepancies,
         f'{len(flood)} main-activity keys; {len(discrepancies)} mismatch(es)','warning')
    # Reach is cumulative, 07 report is IO/hour, and 11 has its own denominator.
    emit('IO-hour report kept at IO grain',all('Insertion Order ID' in x and 'Line Item ID' not in x for x in dataset['reports']['TimeOfDay']),
         '07 report NOT force-joined to line item')
    emit('cumulative reach kept separate',all('Unique Reach: Impression Reach' in x for x in dataset['reports']['Reach']),
         '09 reach snapshots are NOT summed across days')
    emit('verification denominator kept independent',all('Monitored Impressions' in x for x in dataset['reports']['Verification']),
         '11 monitored population not automatically equated to served impressions')
    return {'dataset_id':m['dataset_id'],'currency':cc,'signed_budget':str(budget),
            'source_rows':{k:len(v) for k,v in dataset['reports'].items()},'checks':checks,
            'critical_failures':sum(not c['passed'] for c in checks if c['severity']=='critical'),
            'warnings':sum(not c['passed'] for c in checks if c['severity']=='warning'),
            'ready_to_analyze':all(c['passed'] for c in checks if c['severity']=='critical'),
            'note':'Warnings describe expected report-grain or rounded-sum differences; they never trigger automatic cross-grain additions.'}
