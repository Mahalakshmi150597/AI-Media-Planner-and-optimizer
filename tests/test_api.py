import csv
import io
import pytest
from fastapi.testclient import TestClient
from backend import api
from backend.service import Service
from backend.store import SqliteStore
from scripts.seed import seed

@pytest.fixture
def client(tmp_path,monkeypatch):
    path=str(tmp_path/'api.sqlite3')
    seed(path)
    monkeypatch.setattr(api.app.state,'service',Service(SqliteStore(path)))
    api.app.state.demo_tokens={}
    with TestClient(api.app) as test: yield test

def headers(client,role):
    resp=client.post('/api/auth/demo?role='+role)
    assert resp.status_code==200
    return {'Authorization':'Bearer '+resp.json()['token']}

def test_auth_required(client):
    assert client.get('/api/campaigns').status_code==401
    assert client.get('/api/campaigns',headers={'Authorization':'Bearer wrong'}).status_code==401

def test_list_read_export(client):
    h=headers(client,'planner')
    lst=client.get('/api/campaigns',headers=h).json()
    assert len(lst)==1
    cid=lst[0]['id']
    resp=client.get('/api/campaigns/'+cid+'/export?format=csv',headers=h)
    assert resp.status_code==200
    rows=list(csv.reader(io.StringIO(resp.text)))
    assert len(rows)==6 and rows[0][0]=='Channel'
    assert client.get('/api/campaigns/'+cid+'/export?format=json',headers=h).json()['plan']['version']==1

def test_reviewer_cannot_optimize(client):
    h=headers(client,'reviewer')
    cid=client.get('/api/campaigns',headers=h).json()[0]['id']
    assert client.post('/api/campaigns/'+cid+'/optimize',headers=h).status_code==403

def test_end_to_end_draft_then_reject(client):
    p=headers(client,'planner');r=headers(client,'reviewer')
    cid=client.get('/api/campaigns',headers=p).json()[0]['id']
    proposal=client.post('/api/campaigns/'+cid+'/optimize',headers=p)
    assert proposal.status_code==201
    rec=proposal.json()
    denial=client.post(f'/api/campaigns/{cid}/recommendations/{rec["id"]}/decision',headers=p,json={'decision':'approved','expected_revision':rec['created_revision'],'reason':'I approve'})
    assert denial.status_code==403
    accepted=client.post(f'/api/campaigns/{cid}/recommendations/{rec["id"]}/decision',headers=r,json={'decision':'rejected','expected_revision':rec['created_revision'],'reason':'More evidence is required'})
    assert accepted.status_code==200
    assert accepted.json()['recommendations'][-1]['status']=='rejected'

def test_csv_bad_headers_and_mixed_currency(client):
    p=headers(client,'planner');cid=client.get('/api/campaigns',headers=p).json()[0]['id']
    bad=client.post(f'/api/campaigns/{cid}/performance/csv',headers=p,files={'file':('test.csv',b'bad,x\n1,2','text/csv')})
    assert bad.status_code==422
    body=b'date,channel,currency,spend,impressions,clicks,conversions,revenue\n2026-12-01,search,INR,10,100,3,1,0\n'
    mixed=client.post(f'/api/campaigns/{cid}/performance/csv',headers=p,files={'file':('test.csv',body,'text/csv')})
    assert mixed.status_code==422

def test_no_internal_role_header_override(client):
    p=headers(client,'planner')
    cid=client.get('/api/campaigns',headers=p).json()[0]['id']
    resp=client.post('/api/campaigns/'+cid+'/optimize',headers={'Authorization':'Bearer wrong','X-Demo-Role':'planner'})
    assert resp.status_code==401
