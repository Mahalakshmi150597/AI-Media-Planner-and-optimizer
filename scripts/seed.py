"""Seed a repeatable synthetic campaign with labelled observations.

Run with: python -m scripts.seed
"""
import random
from datetime import date,timedelta
from backend.service import Actor,Service
from backend.models import CampaignCreate,ChannelConstraint,PerformanceImport,PerformanceRow
from backend.store import SqliteStore
from backend.engine import CHANNELS
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def seed(db_path=None):
    db_path=db_path or str(ROOT/'.data'/'mediapilot.sqlite3')
    store=SqliteStore(db_path)
    svc=Service(store)
    actor=Actor('demo-planner','planner')
    legacy=[d for d in store.list(actor.workspace) if d.get('kind')!='dv360']
    if legacy:
        return legacy[0]['id']
    body=CampaignCreate(name='Winter Launch 2026',client='Northstar Outdoor · DEMO',objective='conversions',market='United States',
        audience='Adults 25–44, active lifestyles',start_date=date(2026,12,1),end_date=date(2026,12,28),
        currency='USD',budget_cents=10_000_000, notes='SYNTHETIC DATA ONLY. All benchmarks and performance below are illustrative, not real client data.',
        constraints=[ChannelConstraint(channel='search',min_pct=20,max_pct=42),
                     ChannelConstraint(channel='social',min_pct=16,max_pct=35),
                     ChannelConstraint(channel='ctv',min_pct=12,max_pct=28),
                     ChannelConstraint(channel='display',min_pct=5,max_pct=22),
                     ChannelConstraint(channel='audio',min_pct=0,max_pct=15)])
    doc=svc.create_campaign(actor,body,data_label='SYNTHETIC DEMO · NOT ACTUAL PERFORMANCE')
    doc=svc.generate_plan(actor,doc['id'])
    rng=random.Random(24031)
    rows=[]
    adjustments={'search':1.03,'social':.68,'ctv':1.62,'display':.86,'audio':.94}
    conversion_quality={'search':1.28,'social':.86,'ctv':.58,'display':1.02,'audio':1.00}
    for channel,planned in doc['plan']['amounts'].items():
        total=round(planned*8/28*adjustments[channel])
        days=[total//8]*8
        for i in range(total%8): days[i]+=1
        for i,spend in enumerate(days):
            ref=CHANNELS[channel]
            imp=round(spend/100/ref['cpm']*1000)
            clicks=round(imp*ref['ctr']*(.93+rng.random()*.14))
            conversions=round(clicks*ref['cvr']*conversion_quality[channel])
            rows.append(PerformanceRow(date=date(2026,12,1)+timedelta(days=i),channel=channel,currency='USD',
               spend_cents=spend,impressions=imp,clicks=clicks,conversions=conversions,revenue_cents=conversions*7500))
    svc.import_performance(actor,doc['id'],PerformanceImport(rows=rows,demo=True,source_label='SYNTHETIC DEMO · 8-day labelled replay (not measured)'))
    return doc['id']

if __name__=='__main__':
    print('Seeded campaign:',seed())
