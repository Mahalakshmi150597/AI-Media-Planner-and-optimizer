"""Authenticated CH031 dataset-native API. No live advertising connectors."""
from datetime import date
from typing import Annotated
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,Field
from .dv360_data import catalog,snapshot,diagnose,timeline,iso,dec,D,DatasetError
from .dv360_workflow import DV360Workflow,DomainViolation
from .dv360_validation import validate
from .service import Actor

class DraftRequest(BaseModel):
    line_id:str=Field(min_length=1,max_length=48)
    as_of:str|None=None

class ReviewRequest(BaseModel):
    decision:str
    reason:str=Field(min_length=8,max_length=450)
    expected_revision:int=Field(ge=1)


def make_dv360_router(get_actor,store):
    router=APIRouter(prefix='/api/dv360',tags=['CH031 DV360 intelligence'])
    wf=DV360Workflow(store)
    Auth=Annotated[Actor,Depends(get_actor)]

    def getdata(ds,actor):
        wf.state(actor,ds)  # verifies role, workspace and source ID
        return catalog().get(ds)
    def day_for(dataset,as_of):
        day=as_of or dataset['manifest']['as_of_date']
        try:date.fromisoformat(day)
        except (ValueError,TypeError):raise HTTPException(422,'as_of must be YYYY-MM-DD')
        if day<dataset['manifest']['flight_start'] or day>dataset['manifest']['as_of_date']:
            raise HTTPException(422,'Replay outside available observed date range')
        return day

    @router.get('/catalog')
    def portfolio(actor:Auth):
        if actor.role not in ('planner','reviewer','auditor','admin','campaign_manager','media_director','client_lead','ad_ops_lead'):
            raise HTTPException(403,'Not authorized')
        return {'campaigns':catalog().list(),'count':len(catalog().list()),
                'data_notice':'All 30 campaigns are FICTIONAL organizer-provided DV360 exports; no Google API integration',
                'answer_key':'Evaluator-only: excluded from runtime package'}

    @router.get('/{ds}/brief')
    def brief(ds:str,actor:Auth):
        dat=getdata(ds,actor)
        return {'manifest':dat['manifest'],'signed_brief':dat['summary'],'insertion_orders':dat['ios'],
                'line_items':dat['lines'],'guardrails':dat['guardrails'],'report_sources':dat['report_summaries'],
                'planning_notice':'Signed DV360 IO is the contractual baseline. Social and Search historical performance is not present in the supplied files.'}

    @router.get('/{ds}/validation')
    def validation(ds:str,actor:Auth):
        return validate(getdata(ds,actor))

    @router.get('/{ds}/snapshot')
    def campaign_snapshot(ds:str,actor:Auth,as_of:str|None=None):
        dat=getdata(ds,actor);day=day_for(dat,as_of)
        return snapshot(dat,day)

    @router.get('/{ds}/line/{line_id}/timeline')
    def line_timeline(ds:str,line_id:str,actor:Auth):
        dat=getdata(ds,actor)
        if line_id not in dat['line_index']:raise HTTPException(404,'Line item not found')
        return {'dataset_id':ds,'line_id':line_id,'days':timeline(dat,line_id),'data_type':'OBSERVED + DERIVED'}

    @router.get('/{ds}/line/{line_id}/diagnosis')
    def line_diagnosis(ds:str,line_id:str,actor:Auth,as_of:str|None=None):
        dat=getdata(ds,actor)
        if line_id not in dat['line_index']:raise HTTPException(404,'Line item not found')
        return diagnose(dat,line_id,day_for(dat,as_of))

    @router.get('/{ds}/line/{line_id}/ai-explanation')
    def narrative(ds:str,line_id:str,actor:Auth,as_of:str|None=None):
        dat=getdata(ds,actor)
        if line_id not in dat['line_index']:raise HTTPException(404,'Line item not found')
        from .dv360_ai import explain
        return explain(dat,line_id,day_for(dat,as_of))

    @router.get('/{ds}/state')
    def approvals(ds:str,actor:Auth):
        d=wf.state(actor,ds)
        return {k:d[k] for k in ['dataset_id','revision','recommendations','audit','simulation']}

    @router.post('/{ds}/recommendations',status_code=201)
    def propose(ds:str,request:DraftRequest,actor:Auth):
        dat=getdata(ds,actor)
        return wf.draft(actor,ds,request.line_id,day_for(dat,request.as_of))

    @router.post('/{ds}/recommendations/{rec_id}/decision')
    def decide(ds:str,rec_id:str,request:ReviewRequest,actor:Auth):
        getdata(ds,actor)
        return wf.decide(actor,ds,rec_id,request.decision,request.reason,request.expected_revision)

    @router.get('/{ds}/source/{report_key}')
    def evidence(ds:str,report_key:str,actor:Auth,line_id:str|None=None,as_of:str|None=None):
        dat=getdata(ds,actor);day=day_for(dat,as_of)
        if report_key not in dat['reports']:raise HTTPException(404,'Unknown report source')
        if report_key=='Changes':rows=[r for r in dat['reports'][report_key] if iso(r['Date/Time (UTC)'])<=day]
        else:rows=[r for r in dat['reports'][report_key] if not r.get('Date') or iso(r['Date'])<=day]
        if line_id:
            if line_id not in dat['line_index']:raise HTTPException(404,'Unknown line-item ID')
            rows=[r for r in rows if str(r.get('Line Item ID',r.get('Entity ID','')))==line_id]
        return {'dataset_id':ds,'report':report_key,'as_of':day,'rows':rows[:300],
                'truncated':len(rows)>300,'matched_rows':len(rows),'source':dat['report_summaries'].get(report_key),
                'notice':'Authorized synthetic evidence; display is capped at 300 rows'}

    @router.get('/{ds}/eoc')
    def eoc(ds:str,actor:Auth):
        dat=getdata(ds,actor);m=dat['manifest']
        day=m['as_of_date'];result=snapshot(dat,day)
        completed=day>=m['flight_end']
        quality_counts={'guardrail_breaches':sum(x['guardrails']['status']=='BREACH' for x in result['lines']),
                        'data_quality_flags':sum(x['quality']['status']!='VALID' for x in result['lines'])}
        return {'stage':'END OF CAMPAIGN' if completed else 'IN-FLIGHT REVIEW (NOT FINAL)',
                'observed_through':day,'flight_end':m['flight_end'],'complete':completed,'summary':result,
                'quality':quality_counts,'campaign_pace':result['pacing'],
                'remaining_budget':result['remaining_budget'],
                'accounting_note':'Advertiser-billed revenue, not raw media cost; final billing/ad-server reconciliation unavailable in these fictional exports',
                'recommendations':['Review line-item performance and quality flags','Reconcile actual platform billing externally',
                                   'Preserve this evidence for next planning cycle'],
                'dataset_warning':'No future observations created or implied.'}
    return router
