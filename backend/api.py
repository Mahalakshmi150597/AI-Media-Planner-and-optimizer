"""FastAPI server and optional Lambda ASGI adapter.

Local-demo auth is explicitly loopback-only. In AWS, API Gateway validates
Cognito JWTs and app re-reads claims from the *gateway event*, never headers.
"""
from __future__ import annotations
import csv
import io
import json
import os
import secrets
from pathlib import Path
from typing import Annotated
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from .models import CampaignCreate, PerformanceImport, PerformanceRow, Decision
from .service import Actor, Service, Forbidden
from .engine import PlanningError, CHANNELS, cents
from .store import SqliteStore, DynamoStore, NotFound, Conflict, StoreLimit

ROOT=Path(__file__).resolve().parents[1]
APP_MODE=os.getenv('APP_MODE','local-demo')
if APP_MODE not in {'local-demo','aws'}: raise RuntimeError('APP_MODE must be local-demo or aws')
if APP_MODE=='aws':
    table=os.getenv('DYNAMO_TABLE')
    if not table: raise RuntimeError('DYNAMO_TABLE must be configured for AWS')
    store=DynamoStore(table,os.getenv('AWS_REGION'))
else:
    store=SqliteStore(os.getenv('SQLITE_PATH',str(ROOT/'.data'/'mediapilot.sqlite3')))

service=Service(store)
app=FastAPI(title='MediaPilot N1',version='0.1.0',docs_url='/api/docs' if APP_MODE=='local-demo' else None,
            redoc_url=None,openapi_url='/api/openapi.json' if APP_MODE=='local-demo' else None)
app.state.service=service
app.state.demo_tokens={}

@app.middleware('http')
async def headers(request:Request,call_next):
    r=await call_next(request)
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['X-Frame-Options']='DENY'
    r.headers['Cache-Control']='no-store' if request.url.path.startswith('/api/') else 'no-cache'
    if APP_MODE=='local-demo':
        r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'"
    return r

@app.exception_handler(PlanningError)
async def planning_error(_request:Request,exc:PlanningError): return JSONResponse({'detail':str(exc)},status_code=422)
@app.exception_handler(Conflict)
async def conflict(_request:Request,exc:Conflict): return JSONResponse({'detail':str(exc)},status_code=409)
@app.exception_handler(NotFound)
async def missing(_request:Request,exc:NotFound): return JSONResponse({'detail':str(exc)},status_code=404)
@app.exception_handler(StoreLimit)
async def store_limit(_request:Request,exc:StoreLimit): return JSONResponse({'detail':str(exc)},status_code=413)
@app.exception_handler(Forbidden)
async def forbidden(_request:Request,exc:Forbidden): return JSONResponse({'detail':str(exc)},status_code=403)


def loopback(request:Request):
    # Trust transport address, not user-controlled forwarded headers.
    return request.client and request.client.host in {'127.0.0.1','::1','testclient'}

def get_actor(request:Request, authorization:Annotated[str | None, Header()]=None) -> Actor:
    if APP_MODE=='local-demo':
        if not loopback(request): raise HTTPException(403,'Local demo mode is loopback-only')
        if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Sign in with a local demo session')
        token=authorization[len('Bearer '):]
        actor=app.state.demo_tokens.get(token)
        if not actor: raise HTTPException(401,'Invalid demo session')
        return actor
    # In AWS, verify API Gateway's trusted JWT claims already authenticated by
    # HttpApi JWT authorizer; never accept arbitrary x-user headers.
    aws_event=request.scope.get('aws.event') or {}
    claims=aws_event.get('requestContext',{}).get('authorizer',{}).get('jwt',{}).get('claims',{})
    sub=claims.get('sub')
    if not sub: raise HTTPException(401,'Verified Cognito identity required')
    groups=claims.get('cognito:groups', '')
    if isinstance(groups,str): groups=[x.strip() for x in groups.strip('[]').split(',')]
    mapping={'N1Admin':'admin','N1Reviewer':'reviewer','N1Planner':'planner','N1Auditor':'auditor','N1CampaignManager':'campaign_manager','N1MediaDirector':'media_director','N1ClientLead':'client_lead','N1AdOpsLead':'ad_ops_lead'}
    role=next((mapping[g] for g in ['N1Admin','N1MediaDirector','N1CampaignManager','N1ClientLead','N1AdOpsLead','N1Reviewer','N1Planner','N1Auditor'] if g in groups),None)
    if not role: raise HTTPException(403,'Approved Cognito group membership required')
    return Actor(sub,role,'nxt24-demo')

@app.get('/api/status')
def status(actor:Annotated[Actor,Depends(get_actor)]):
    return {'ok':True,'name':'MediaPilot','mode':APP_MODE,'role':actor.role,'workspace':actor.workspace,
            'data': 'DEMO dataset is synthetic; AWS deployment not implied by local execution',
            'ai':'Deterministic planning and evidence rules; Bedrock optional, not activated locally'}

@app.post('/api/auth/demo')
def demo_signin(request:Request, role:str='planner'):
    if APP_MODE!='local-demo' or not loopback(request): raise HTTPException(404,'Unavailable')
    if role not in {'planner','reviewer','auditor','campaign_manager','media_director','client_lead','ad_ops_lead'}: raise HTTPException(422,'Unsupported role')
    # A freshly generated memory-only token; valid only for this local process.
    token=secrets.token_urlsafe(36)
    actor=Actor(f'demo-{role}',role)
    app.state.demo_tokens[token]=actor
    # Bound memory and ensure a plausible expiry via restart.
    if len(app.state.demo_tokens)>200: app.state.demo_tokens=dict(list(app.state.demo_tokens.items())[-100:])
    return {'token':token,'user':actor.user_id,'role':role,'mode':'LOCAL DEMO ONLY'}

@app.get('/api/channels')
def channels(_actor:Annotated[Actor,Depends(get_actor)]):
    return [{'id':k,**v} for k,v in CHANNELS.items()]

@app.get('/api/campaigns')
def list_campaigns(actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.list_campaigns(actor)

@app.post('/api/campaigns',status_code=201)
def create_campaign(body:CampaignCreate,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.create_campaign(actor,body)

@app.get('/api/campaigns/{campaign_id}')
def get_campaign(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.get_campaign(actor,campaign_id)

@app.post('/api/campaigns/{campaign_id}/plan')
def plan(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.generate_plan(actor,campaign_id)

@app.post('/api/campaigns/{campaign_id}/performance')
def performance(body:PerformanceImport,campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.import_performance(actor,campaign_id,body)

@app.post('/api/campaigns/{campaign_id}/performance/csv')
async def import_csv(campaign_id:str, actor:Annotated[Actor,Depends(get_actor)],file:UploadFile=File(...)):
    if file.content_type not in {'text/csv','application/vnd.ms-excel','application/octet-stream'} and not (file.filename or '').lower().endswith('.csv'):
        raise HTTPException(415,'CSV file required')
    raw=await file.read(1_048_577)
    if len(raw)>1_048_576: raise HTTPException(413,'CSV upload exceeds 1 MB')
    try:
        data=raw.decode('utf-8-sig')
        if '\x00' in data: raise ValueError('Null bytes are not permitted')
        rows=list(csv.DictReader(io.StringIO(data)))
        expected={'date','channel','currency','spend','impressions','clicks','conversions','revenue'}
        if not rows or not expected.issubset(rows[0].keys()):
            raise ValueError('CSV headers required: date,channel,currency,spend,impressions,clicks,conversions,revenue')
        if len(rows)>5000: raise ValueError('Maximum 5,000 rows')
        parsed=[]
        for ix,row in enumerate(rows,2):
            try:
                parsed.append(PerformanceRow(date=row['date'],channel=row['channel'].strip(),currency=row['currency'].strip(),
                    spend_cents=cents(row['spend']),impressions=int(row['impressions']),clicks=int(row['clicks']),
                    conversions=int(row['conversions']),revenue_cents=cents(row['revenue'])))
            except (ValidationError,ValueError,KeyError) as ex: raise ValueError(f'CSV row {ix}: {str(ex)[:180]}') from ex
        body=PerformanceImport(rows=parsed,source_label=(file.filename or 'Uploaded CSV')[:150],demo=(file.filename or '').startswith('SYNTHETIC_DEMO_'))
        return app.state.service.import_performance(actor,campaign_id,body)
    except (ValueError,UnicodeDecodeError) as e:
        raise HTTPException(422,str(e)) from e

@app.get('/api/campaigns/{campaign_id}/review')
def review(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.review(actor,campaign_id)

@app.get('/api/campaigns/{campaign_id}/explanation')
def explanation(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    from .narrative import explain
    doc=app.state.service.get_campaign(actor,campaign_id)
    try:
        return explain(doc)
    except Exception:
        # No provider details, secrets or stack traces in API responses.
        raise HTTPException(503,'AI explanation temporarily unavailable; inspect deterministic evidence in the performance tab')

@app.post('/api/campaigns/{campaign_id}/optimize',status_code=201)
def optimize(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.optimize(actor,campaign_id)

@app.post('/api/campaigns/{campaign_id}/recommendations/{rec_id}/decision')
def decide(campaign_id:str,rec_id:str,body:Decision,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.decide(actor,campaign_id,rec_id,body)

@app.get('/api/campaigns/{campaign_id}/audit')
def audit(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)]):
    return app.state.service.get_campaign(actor,campaign_id)['audit']

@app.get('/api/campaigns/{campaign_id}/export')
def export(campaign_id:str,actor:Annotated[Actor,Depends(get_actor)],format:str='csv'):
    doc=app.state.service.get_campaign(actor,campaign_id)
    if not doc.get('plan'): raise HTTPException(422,'No plan generated')
    if format=='json':
        payload={'campaign':{k:doc[k] for k in ['id','name','client','objective','budget_cents','currency','data_label']},
                 'plan':doc['plan'],'recommendations':doc['recommendations'],'audit':doc['audit'],
                 'notice':'DEMO inputs and model assumptions are hypothetical; approved plans are simulation only'}
        return Response(json.dumps(payload,indent=2),media_type='application/json',
                        headers={'Content-Disposition':'attachment; filename="mediapilot-plan.json"'})
    if format!='csv': raise HTTPException(422,'Format must be csv or json')
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['Channel','Allocation USD','Share %','Projected Impressions','Projected Clicks','Projected Conversions','Data Type'])
    for k,v in doc['plan']['projection']['channels'].items():
        writer.writerow([CHANNELS[k]['name'],f"{v['spend_cents']/100:.2f}",v['share_pct'],v['impressions'],v['clicks'],v['conversions'],'PROJECTED DEMO ASSUMPTIONS'])
    return Response(buf.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="mediapilot-plan.csv"'})

from .dv360_routes import make_dv360_router
from .dv360_data import DatasetError
from .dv360_workflow import DomainViolation

@app.exception_handler(DatasetError)
async def dataset_error(_request:Request,exc:DatasetError): return JSONResponse({'detail':str(exc)},status_code=422)
@app.exception_handler(DomainViolation)
async def domain_error(_request:Request,exc:DomainViolation): return JSONResponse({'detail':str(exc)},status_code=422)
app.include_router(make_dv360_router(get_actor,store))

if APP_MODE=='local-demo':
    @app.get('/dv360.html',response_class=HTMLResponse)
    @app.get('/dv360',response_class=HTMLResponse)
    def dv360_home(): return (ROOT/'frontend'/'dv360.html').read_text(encoding='utf-8')

if APP_MODE=='local-demo':
    @app.get('/config.json')
    def config(): return {'mode':'local-demo','apiBase':''}
    app.mount('/assets',StaticFiles(directory=str(ROOT/'frontend'/'assets')),name='assets')
    @app.get('/',response_class=HTMLResponse)
    def index(): return (ROOT/'frontend'/'index.html').read_text(encoding='utf-8')

try:
    from mangum import Mangum
    handler=Mangum(app,lifespan='off')
except ImportError:
    handler=None  # Optional AWS packaging dependency; installed by SAM.
