from datetime import date
import pytest
from backend.models import CampaignCreate, ChannelConstraint, PerformanceRow, PerformanceImport, Decision
from backend.service import Service, Actor, Forbidden
from backend.store import SqliteStore,Conflict,NotFound
from backend.engine import PlanningError
from scripts.seed import seed

@pytest.fixture
def env(tmp_path):
    path=str(tmp_path/'test.sqlite3')
    sid=seed(path)
    svc=Service(SqliteStore(path))
    planner=Actor('planner-a','planner')
    reviewer=Actor('reviewer-b','reviewer')
    auditor=Actor('auditor-c','auditor')
    return svc,sid,planner,reviewer,auditor

def test_seed_has_exact_plan_and_evidence(env):
    s,i,p,r,a=env
    d=s.get_campaign(p,i)
    assert sum(d['plan']['amounts'].values())==d['budget_cents']
    assert len(d['performance'])==40
    assert d['performance_source']['demo']
    observed=s.review(p,i)
    assert 'ctv' in [q['channel'] for q in observed['anomalies']]
    assert all('SYNTHETIC REPLAY' in q['evidence'] or 'Recorded' in q['evidence'] for q in observed['anomalies'])

def test_pending_approval_and_four_eyes(env):
    s,i,p,r,a=env
    proposal=s.optimize(p,i)
    assert proposal['status']=='pending_review'
    with pytest.raises(Forbidden):
        s.decide(p,i,proposal['id'],Decision(decision='approved',expected_revision=proposal['created_revision'],reason='reviewed'))
    # Reviewer can approve and plan changes only to simulation
    before=s.get_campaign(p,i)
    after=s.decide(r,i,proposal['id'],Decision(decision='approved',expected_revision=proposal['created_revision'],reason='Evidence and constraints reviewed'))
    assert after['plan']['label'].startswith('SIMULATED')
    assert after['plan_version']==before['plan_version']+1
    assert after['plan']['amounts']==proposal['proposed_amounts']
    with pytest.raises(Conflict):
        s.decide(r,i,proposal['id'],Decision(decision='approved',expected_revision=proposal['created_revision'],reason='Repeat approval denied'))

def test_author_cannot_approve_own_draft(env):
    s,i,p,r,a=env
    proposal=s.optimize(p,i)
    evil=Actor('planner-a','reviewer')
    with pytest.raises(Forbidden,match='Four-eyes'):
        s.decide(evil,i,proposal['id'],Decision(decision='approved',expected_revision=proposal['created_revision'],reason='Not independent'))

def test_rejection_preserves_plan(env):
    s,i,p,r,a=env
    prior=s.get_campaign(p,i)['plan']
    proposal=s.optimize(p,i)
    d=s.decide(r,i,proposal['id'],Decision(decision='rejected',expected_revision=proposal['created_revision'],reason='Need clearer evidence'))
    assert d['plan']==prior
    assert d['recommendations'][-1]['status']=='rejected'

def test_stale_approval_invalidated_by_new_import(env):
    s,i,p,r,a=env
    proposal=s.optimize(p,i)
    old=s.get_campaign(p,i)
    rows=[PerformanceRow.model_validate(q) for q in old['performance']]
    s.import_performance(p,i,PerformanceImport(rows=rows,source_label='New synthetic replay',demo=True))
    with pytest.raises(Conflict,match='invalidated'):
        s.decide(r,i,proposal['id'],Decision(decision='approved',expected_revision=proposal['created_revision'],reason='Stale'))

def test_cannot_modify_plan_after_performance(env):
    s,i,p,r,a=env
    with pytest.raises(PlanningError,match='Cannot regenerate'):
        s.generate_plan(p,i)

def test_auditor_cannot_mutate(env):
    s,i,p,r,a=env
    with pytest.raises(Forbidden):s.optimize(a,i)
    assert s.review(a,i)['as_of']=='2026-12-08'

def test_cross_workspace_isolation(env):
    s,i,p,r,a=env
    outsider=Actor('other-planner','planner','another-workspace')
    assert not s.list_campaigns(outsider)
    with pytest.raises(NotFound):s.get_campaign(outsider,i)

def test_duplicate_import_denied(env):
    s,i,p,r,a=env
    row=PerformanceRow(date=date(2026,12,1),channel='search',spend_cents=100,impressions=100,clicks=3,conversions=0,revenue_cents=0)
    with pytest.raises(PlanningError,match='Duplicate daily'):
        s.import_performance(p,i,PerformanceImport(rows=[row,row],source_label='Synthetic performance batch'))

def test_outside_flight_denied(env):
    s,i,p,r,a=env
    row=PerformanceRow(date=date(2026,11,1),channel='search',spend_cents=100,impressions=100,clicks=3,conversions=0)
    with pytest.raises(PlanningError,match='outside the approved flight'):
        s.import_performance(p,i,PerformanceImport(rows=[row],source_label='Synthetic performance batch'))

def test_reviewer_cannot_make_plan(env):
    s,i,p,r,a=env
    with pytest.raises(Forbidden):s.generate_plan(r,i)

def test_invalid_currencies_rejected():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):PerformanceRow(date=date(2026,12,1),channel='search',currency='INR',spend_cents=100,impressions=50,clicks=2,conversions=1)

def test_spend_beyond_budget_denied(env):
    s,i,p,r,a=env
    row=PerformanceRow(date=date(2026,12,1),channel='search',spend_cents=20_000_000,impressions=100,clicks=0,conversions=0)
    with pytest.raises(PlanningError,match='exceeds budget'):
        s.import_performance(p,i,PerformanceImport(rows=[row],source_label='Synthetic invalid batch'))
