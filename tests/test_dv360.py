"""P0 source-adapter, media arithmetic, replay, audit and security checks."""
from datetime import date
from pathlib import Path
import zipfile
import pytest
from fastapi.testclient import TestClient
from backend.dv360_data import catalog,assessment,compute_metric,snapshot,diagnose,timeline,dec,D,DatasetError
from backend.dv360_workflow import DV360Workflow,DomainViolation
from backend.service import Actor,Forbidden
from backend.store import SqliteStore,Conflict
from backend.api import app


def test_30_campaign_contract():
    c=catalog();assert len(c.list())==30
    assert len({x['market'] for x in c.list()})==10
    assert len({x['currency'] for x in c.list()})==9
    assert sum(int(x['line_items']) for x in c.list())==110
    assert sum(int(x['insertion_orders']) for x in c.list())==60


def test_all_campaigns_are_parseable_and_replayable():
    c=catalog()
    for meta in c.list():
        d=c.get(meta['dataset_id']);assert len(d['lines'])==int(meta['line_items'])
        assert len(d['reports']['Standard'])==int(meta['days_of_data'])*len(d['lines'])
        s=snapshot(d,meta['as_of_date'])
        assert s['currency']==meta['currency'] and len(s['lines'])==len(d['lines'])


def test_runtime_dataset_has_no_answer_key():
    with zipfile.ZipFile(catalog().path) as z:
        assert not any('_answer_key/' in x for x in z.namelist())


def test_signed_line_budgets_reconcile():
    for meta in catalog().list():
        data=catalog().get(meta['dataset_id'])
        assert sum((D(x['Budget ('+meta['currency']+')']) for x in data['lines']),D(0))==D(meta['total_budget'])


def test_golden_ds14_recovery_is_computed_not_hardcoded():
    d=catalog().get('DS14');result=timeline(d,'469468196')
    assert [x['quadrant'] for x in result]==['Q4']*5+['Q3']*3+['Q1']*2
    assert result[-1]['pacing']>0.9 and result[-1]['kpi_index']>1.0
    events=diagnose(d,'469468196',result[-1]['date'])['changes']
    assert any('Bid' in x['field'] for x in events)


def test_cpp_as_revenue_not_media_cost():
    d=catalog().get('DS14');line='469468196';r=[x for x in d['reports']['Standard'] if x['Line Item ID']==line][:3]
    actual=compute_metric('CPA',r)
    sumspend=sum((D(x['Revenue (Adv Currency)']) for x in r),D(0))
    sumconv=sum((D(x['Total Conversions']) for x in r),D(0))
    assert actual==sumspend/sumconv
    assert sumspend!=sum((D(x['Media Cost (Advertiser Currency)']) for x in r),D(0))


def test_percent_parser_and_zero_denominators():
    assert dec('0.11%')==D('.0011')
    assert dec('98.98%')==D('.9898')
    assert compute_metric('CPA',[{'Revenue (Adv Currency)':'100','Total Conversions':'0'}]) is None


def test_replay_cannot_use_future_unobserved_dates():
    d=catalog().get('DS14')
    with pytest.raises(DatasetError):assessment(d,'469468196','2026-12-01')


def test_viewability_guardrail_excludes_ctv():
    d=catalog().get('DS01');line=next(x for x in d['lines'] if x['Type']=='Connected TV')
    a=assessment(d,str(line['Line Item ID']),d['manifest']['as_of_date'])
    assert a['guardrails']['viewability'] is None


def test_date_gating_of_change_evidence():
    d=catalog().get('DS14')
    a=diagnose(d,'469468196','2026-11-16')
    assert all(x['date']<='2026-11-16' for x in a['changes'])
    b=diagnose(d,'469468196','2026-11-21')
    assert any(x['date']=='2026-11-17' for x in b['changes'])


def test_authorization_and_simulation_workflow(tmp_path):
    wf=DV360Workflow(SqliteStore(str(tmp_path/'db.sqlite')))
    planner=Actor('person-a','planner','workspace-1')
    director=Actor('person-b','media_director','workspace-1')
    another=Actor('person-c','auditor','workspace-2')
    doc=wf.state(planner,'DS14');assert doc['revision']==1
    finding=wf.draft(planner,'DS14','469468196','2026-11-20')
    id=finding['proposal']['id'];rev=finding['revision']
    assert finding['proposal']['status']=='pending_review'
    with pytest.raises(Forbidden):wf.decide(planner,'DS14',id,'approve','Approved on evidence',rev)
    with pytest.raises(Conflict):wf.decide(director,'DS14',id,'approve','Approved on evidence',rev-1)
    with pytest.raises(Forbidden):wf.state(Actor('x','stranger'),'DS14')
    assert wf.state(another,'DS14')['recommendations']==[]  # isolated workspace
    accepted=wf.decide(director,'DS14',id,'approve','Approved for simulation only',rev)
    assert accepted['status']=='approved_simulation'
    assert len(wf.state(planner,'DS14')['audit'])==2
    with pytest.raises(Conflict):wf.decide(director,'DS14',id,'approve','Second attempt blocked',accepted['revision'])


def test_no_apply_when_tracking_quality_is_suspect(tmp_path):
    wf=DV360Workflow(SqliteStore(str(tmp_path/'db2.sqlite')))
    prop=wf.draft(Actor('planner','planner'),'DS14','469468196','2026-11-21')['proposal']
    assert prop['data_type']=='PROPOSED / NOT IMPLEMENTED'
    assert 'simul' in prop['risks'][-1].lower()


def test_http_replay_auth_source_and_invalid_date():
    client=TestClient(app)
    assert client.get('/api/dv360/catalog').status_code==401
    token=client.post('/api/auth/demo?role=auditor').json()['token']
    h={'Authorization':'Bearer '+token}
    p=client.get('/api/dv360/catalog',headers=h);assert p.status_code==200 and p.json()['count']==30
    s=client.get('/api/dv360/DS14/snapshot?as_of=2026-11-21',headers=h)
    assert s.status_code==200 and s.json()['lines'][0]['quadrant']=='Q1'
    assert client.get('/api/dv360/DS14/snapshot?as_of=2027-01-01',headers=h).status_code==422
    assert client.get('/api/dv360/DS14/source/Standard?as_of=2026-11-14&line_id=469468196',headers=h).status_code==200
    assert client.get('/api/dv360/DS14/source/_answer_key',headers=h).status_code==404
    assert client.post('/api/dv360/DS14/recommendations',headers=h,json={'line_id':'469468196'}).status_code==403


def test_http_ui_and_assets():
    client=TestClient(app)
    assert client.get('/dv360.html').status_code==200
    assert 'Flight Intelligence' in client.get('/dv360.html').text
    assert client.get('/assets/dv360.js').status_code==200
    assert client.get('/assets/dv360.css').status_code==200


def test_validation_of_all_30_campaigns_has_no_critical_failures():
    from backend.dv360_validation import validate
    warnings={}
    for meta in catalog().list():
        report=validate(catalog().get(meta['dataset_id']))
        assert report['critical_failures']==0
        assert report['ready_to_analyze']
        if report['warnings']:
            warnings[meta['dataset_id']]=report['warnings']
    # The known source breakdown reconciliation warnings remain visible;
    # do not silently conceal them or use them as validated perfect joins.
    assert warnings=={'DS05':5,'DS13':5,'DS28':5}


def test_ai_explanation_is_read_only_and_falls_back(monkeypatch):
    from backend.dv360_ai import explain
    monkeypatch.delenv('BEDROCK_MODEL_ID',raising=False)
    a=explain(catalog().get('DS14'),'469468196','2026-11-21')
    assert a['mode']=='deterministic'
    assert a['evidence'] and 'approval' in a['text'].lower()
    client=TestClient(app)
    token=client.post('/api/auth/demo?role=auditor').json()['token']
    url='/api/dv360/DS14/line/469468196/ai-explanation?as_of=2026-11-21'
    assert client.get(url).status_code==401
    assert client.get(url,headers={'Authorization':'Bearer '+token}).json()['mode']=='deterministic'


def test_runtime_rejects_poisoned_zip_and_oversized_files(tmp_path):
    from backend.dv360_data import Catalog
    from zipfile import ZipFile,ZIP_DEFLATED
    bad=tmp_path/'evil.zip'
    with ZipFile(bad,'w',ZIP_DEFLATED) as z:
        z.writestr('CH031_DV360_Synthetic_Datasets/../_answer_key/private.csv','id,label\\n1,q4')
    with pytest.raises(DatasetError,match='Disallowed'):
        Catalog(bad)
    large=tmp_path/'large.zip'
    with ZipFile(large,'w',ZIP_DEFLATED) as z:
        z.writestr('CH031_DV360_Synthetic_Datasets/dummy.csv','x'*10_000_001)
    with pytest.raises(DatasetError,match='limits'):
        Catalog(large)
