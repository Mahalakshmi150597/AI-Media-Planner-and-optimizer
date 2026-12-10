"""Generate reproducible synthetic artifacts independently of the live local DB."""
from pathlib import Path
from tempfile import TemporaryDirectory
from csv import DictWriter
import json
from .seed import seed
from backend.store import SqliteStore
from backend.service import Actor,Service
from backend.engine import CHANNELS,estimate

root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as tmp:
    cid=seed(tmp+'/demo.sqlite3')
    svc=Service(SqliteStore(tmp+'/demo.sqlite3'))
    p=Actor('demo-planner','planner')
    doc=svc.get_campaign(p,cid)
    review=svc.review(p,cid)
    fixture={'name':doc['name'],'client':doc['client'],'market':doc['market'],'objective':doc['objective'],'audience':doc['audience'],
             'currency':'USD','budget_cents':doc['budget_cents'],'start_date':doc['start_date'],'end_date':doc['end_date'],
             'constraints':doc['constraints'],'notice':'SYNTHETIC DEMO — all assumptions and data are invented for testing.'}
    (root/'fixtures'/'SYNTHETIC_DEMO_campaign_brief.json').write_text(json.dumps(fixture,indent=2))
    with (root/'fixtures'/'SYNTHETIC_DEMO_performance.csv').open('w',newline='') as f:
        w=DictWriter(f,fieldnames=['date','channel','currency','spend','impressions','clicks','conversions','revenue'])
        w.writeheader()
        for r in doc['performance']:
            w.writerow({**{k:r[k] for k in ['date','channel','currency','impressions','clicks','conversions']},
                        'spend':f"{r['spend_cents']/100:.2f}",'revenue':f"{r['revenue_cents']/100:.2f}"})
    (root/'evidence'/'sample_plan.json').write_text(json.dumps({'label':'PROJECTED · SYNTHETIC DEMO',
         'plan':doc['plan'],'client':doc['client'],'budget_cents':doc['budget_cents']},indent=2))
    rec=svc.optimize(p,cid)
    (root/'evidence'/'sample_optimization.json').write_text(json.dumps({'label':'PROPOSED ONLY · NOT APPROVED OR APPLIED',
          'recommendation':rec},indent=2))
    metric={'synthetic':True,'budget_cents':doc['budget_cents'],
           'planned_total_cents':sum(doc['plan']['amounts'].values()),
           'fair_share_projected_conversions':doc['plan']['baseline']['projection']['total']['conversions'],
           'recommended_projected_conversions':doc['plan']['projection']['total']['conversions'],
           'observed_replay_spend_cents':review['total_spent_cents'],
           'flagged_channels':[a['channel'] for a in review['anomalies']],
           'performance_rows':len(doc['performance']),
           'optimization_locks_prior_spend':all(rec['proposed_amounts'][k]>=v for k,v in rec['locked_spent_cents'].items())}
    (root/'evidence'/'demo_metrics.json').write_text(json.dumps(metric,indent=2))
    print(json.dumps(metric,indent=2))
