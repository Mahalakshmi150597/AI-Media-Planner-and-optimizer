"""Protected business workflows shared by local FastAPI and AWS Lambda."""
from __future__ import annotations
from datetime import datetime, timezone
import copy
import hashlib
import json
import uuid
from .engine import allocate, equal_allocation_baseline, check_constraints, estimate, performance_review, make_optimization, PlanningError
from .models import CampaignCreate, PerformanceImport, Decision
from .store import NotFound, Conflict

class Forbidden(Exception): pass

class Actor:
    def __init__(self, user_id: str, role: str, workspace: str='nxt24-demo'):
        self.user_id=user_id
        self.role=role
        self.workspace=workspace


def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')

def audit(doc:dict, actor:Actor, action:str, details:str):
    doc.setdefault('audit',[]).append({'event_id':str(uuid.uuid4()),'timestamp':now(),
                   'actor':actor.user_id,'role':actor.role,'action':action,'details':details,
                   'revision_before':doc['revision']})

def require(actor:Actor, *roles:str):
    if actor.role not in roles: raise Forbidden(f'Role {actor.role} is not authorized for this action')


def _payload(doc):
    data=copy.deepcopy(doc)
    return data

class Service:
    def __init__(self,store): self.store=store

    def list_campaigns(self, actor:Actor):
        require(actor,'planner','reviewer','auditor','admin')
        docs=self.store.list(actor.workspace)
        return [{k:doc[k] for k in ['id','name','client','objective','currency','budget_cents','start_date','end_date','revision','plan_version','created_at','data_label']} for doc in docs if doc.get('kind')!='dv360']

    def get_campaign(self, actor:Actor, campaign_id:str):
        require(actor,'planner','reviewer','auditor','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        return _payload(doc)

    def create_campaign(self,actor:Actor,body:CampaignCreate,data_label:str='USER SUPPLIED'):
        require(actor,'planner','admin')
        d=body.model_dump(mode='json')
        check_constraints(d['budget_cents'], d['constraints'])
        doc={**d, 'id':str(uuid.uuid4()),'workspace':actor.workspace,
             'revision':1,'plan_version':0,'plan':None,'plan_history':[],
             'recommendations':[],'performance':[], 'performance_source':None,
             'created_at':now(),'updated_at':now(),'data_label':data_label,'audit':[]}
        audit(doc,actor,'CAMPAIGN_CREATED',f'{d["name"]}: budget {d["budget_cents"]} minor units; user constraints checked')
        self.store.create(doc)
        return _payload(doc)

    def generate_plan(self,actor:Actor,campaign_id:str):
        require(actor,'planner','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        if doc.get('performance'):
            raise PlanningError('Cannot regenerate initial plan after importing performance; use optimization and approval')
        model=allocate(doc['budget_cents'],doc['constraints'],objective=doc['objective'])
        projection=estimate(model['amounts'],doc['objective'])
        baseline=equal_allocation_baseline(doc['budget_cents'],doc['constraints'])
        model['baseline']={'name':'Constraints-feasible fair-share comparator', 'amounts':baseline,'projection':estimate(baseline,doc['objective']), 'notice':'Both plans evaluated with the SAME hypothetical response assumptions. This comparison does not prove incremental lift or production outcomes.'}
        if doc.get('plan'):
            doc['plan_history'].append({'version':doc['plan_version'],'amounts':doc['plan']['amounts'],'status':'superseded'})
        doc['plan_version']+=1
        doc['plan']={**model,'projection':projection,'version':doc['plan_version'],'approved_at':None,
                     'label':'INITIAL PLAN · simulation only', 'created_at':now()}
        doc['updated_at']=now()
        audit(doc,actor,'PLAN_GENERATED',f'Exact allocated cents {sum(model["amounts"].values())}; no live platform write')
        return self.store.save(doc,doc['revision'])

    def import_performance(self,actor:Actor,campaign_id:str,body:PerformanceImport):
        require(actor,'planner','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        if not doc.get('plan'): raise PlanningError('Generate a plan before importing performance')
        allowed={c['channel'] for c in doc['constraints'] if c['eligible']}
        seen=set()
        for row in body.rows:
            if row.channel not in allowed: raise PlanningError(f'Performance channel {row.channel} not eligible in the plan')
            if not (doc['start_date']<=row.date.isoformat()<=doc['end_date']):
                raise PlanningError(f'Performance date {row.date} is outside the approved flight')
            unique=(row.date.isoformat(),row.channel)
            if unique in seen: raise PlanningError(f'Duplicate daily performance row: {unique}')
            seen.add(unique)
        values=[r.model_dump(mode='json') for r in body.rows]
        if sum(r['spend_cents'] for r in values)>doc['budget_cents']:
            raise PlanningError('Imported spend exceeds budget; human resolution required before continuing')
        # Full replacement, never additive to avoid double-counting. Existing recs become stale via version check.
        doc['performance']=values
        digest=hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()
        doc['performance_source']={'name':body.source_label,'demo':body.demo,'rows':len(values),'sha256':digest,'imported_at':now()}
        doc['updated_at']=now()
        audit(doc,actor,'PERFORMANCE_IMPORTED',f'{len(values)} daily observations; {"DEMO" if body.demo else "USER"} data; sha256 {digest[:12]}')
        return self.store.save(doc,doc['revision'])

    def review(self,actor:Actor,campaign_id:str):
        require(actor,'planner','reviewer','auditor','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        return performance_review(doc)

    def optimize(self,actor:Actor,campaign_id:str):
        require(actor,'planner','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        draft=make_optimization(doc)
        doc['updated_at']=now()
        draft.update({'id':str(uuid.uuid4()),'author':actor.user_id,'created_at':now(),
                      'base_plan_version':doc['plan_version'],'created_revision':doc['revision']+1,
                      'decision':None,'reviewer':None,'review_reason':None,'reviewed_at':None})
        doc['recommendations'].append(draft)
        audit(doc,actor,'OPTIMIZATION_DRAFTED',f'Draft {draft["id"]}: awaiting reviewer approval; no platform changes')
        self.store.save(doc,doc['revision'])
        return draft

    def decide(self,actor:Actor,campaign_id:str,rec_id:str,body:Decision):
        require(actor,'reviewer','admin')
        doc=self.store.read(campaign_id,actor.workspace)
        rec=next((r for r in doc['recommendations'] if r['id']==rec_id),None)
        if not rec: raise NotFound('Recommendation not found')
        if rec['status']!='pending_review': raise Conflict('Recommendation already decided')
        if rec['created_revision']!=doc['revision'] or body.expected_revision!=doc['revision']:
            raise Conflict('Approval invalidated by changed campaign version; generate a fresh recommendation')
        if rec['base_plan_version']!=doc['plan_version']:
            raise Conflict('Plan version has changed; recommendation is stale')
        if rec['author']==actor.user_id:
            raise Forbidden('Four-eyes approval: author cannot approve or reject their own recommendation')
        rec.update({'status':body.decision, 'decision':body.decision,'reviewer':actor.user_id,
                    'review_reason':body.reason,'reviewed_at':now()})
        if body.decision=='approved':
            # Only apply to simulated plan; already spent is locked from the deterministic optimizer.
            doc['plan_history'].append({'version':doc['plan_version'],'amounts':doc['plan']['amounts'],'status':'superseded'})
            doc['plan_version']+=1
            doc['plan']={**doc['plan'],'amounts':rec['proposed_amounts'],'projection':rec['projection'],
                         'version':doc['plan_version'],'approved_at':now(),
                         'label':'SIMULATED APPROVED PLAN · not published to any ad platform'}
            audit(doc,actor,'SIMULATED_PLAN_APPROVED',f'Applied recommendation {rec_id} to simulation ONLY; no live connector')
        else:
            audit(doc,actor,'RECOMMENDATION_REJECTED',f'Rejected recommendation {rec_id}; plan unchanged')
        doc['updated_at']=now()
        return self.store.save(doc,doc['revision'])
