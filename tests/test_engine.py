from datetime import date
import pytest
from backend.engine import CHANNELS,allocate,equal_allocation_baseline,check_constraints,estimate,performance_review,safe_div,PlanningError

B=10_000_000
CONSTRAINTS=[{'channel':'search','min_pct':20,'max_pct':42,'eligible':True},
             {'channel':'social','min_pct':16,'max_pct':35,'eligible':True},
             {'channel':'ctv','min_pct':12,'max_pct':28,'eligible':True},
             {'channel':'display','min_pct':5,'max_pct':22,'eligible':True},
             {'channel':'audio','min_pct':0,'max_pct':15,'eligible':True}]

def test_exact_budget_and_ranges():
    a=allocate(B,CONSTRAINTS)
    assert sum(a['amounts'].values())==B
    for c in CONSTRAINTS:
        k=c['channel']; val=a['amounts'][k]
        assert B*c['min_pct']//100 <= val <= B*c['max_pct']//100
    assert a==allocate(B,CONSTRAINTS)

def test_infeasible_minima():
    cc=[dict(c) for c in CONSTRAINTS];cc[0].update({'min_pct':70,'max_pct':100});cc[1].update({'min_pct':50,'max_pct':100})
    with pytest.raises(PlanningError, match='minimums'):check_constraints(B,cc)

def test_infeasible_maxima():
    cc=[dict(c) for c in CONSTRAINTS]
    for c in cc:c['max_pct']=15;c['min_pct']=0
    with pytest.raises(PlanningError, match='maximums'):check_constraints(B,cc)

def test_prohibited_channel_excluded_and_nonzero_limits_denied():
    cc=[dict(c) for c in CONSTRAINTS];cc[-1].update({'eligible':False,'min_pct':0,'max_pct':0})
    a=allocate(B,cc);assert a['amounts']['audio']==0
    cc[-1]['min_pct']=1
    with pytest.raises(PlanningError,match='Excluded channel'):allocate(B,cc)

def test_locking_spend_and_cap_overrun():
    lock={'ctv':2_200_000,'search':1_000_000}
    a=allocate(B,CONSTRAINTS,locked=lock)
    assert all(a['amounts'][k]>=v for k,v in lock.items())
    assert sum(a['amounts'].values())==B
    with pytest.raises(PlanningError,match='exceeds its max cap'):allocate(B,CONSTRAINTS,locked={'ctv':2_900_000})

def test_zero_denominator_suppressed():
    assert safe_div(10,0) is None
    assert safe_div(0,10)==0

def test_projection_labelled_and_ranges_are_sensitivity():
    a=allocate(B,CONSTRAINTS)
    e=estimate(a['amounts'],'conversions')
    assert e['total']['spend_cents']==B
    assert 'PROJECTED' in e['label']
    assert 'NOT a statistically estimated confidence interval' in e['assumptions']

def test_cent_precision_edge():
    cc=[{'channel':'search','min_pct':0,'max_pct':100,'eligible':True}]
    assert allocate(1,cc)['amounts']['search']==1

def test_duplicate_channel_rejected():
    with pytest.raises(PlanningError,match='Duplicate'):allocate(B,CONSTRAINTS+[CONSTRAINTS[0]])

def test_mixed_channel_unknown_rejected():
    with pytest.raises(PlanningError,match='Unsupported'):allocate(B,[{'channel':'unknown','min_pct':0,'max_pct':100,'eligible':True}])


def test_business_goal_changes_channel_mix():
    conversions=allocate(B,CONSTRAINTS,objective='conversions')['amounts']
    reach=allocate(B,CONSTRAINTS,objective='reach')['amounts']
    traffic=allocate(B,CONSTRAINTS,objective='traffic')['amounts']
    assert conversions != reach
    assert reach != traffic
    assert all(sum(m.values())==B for m in [conversions,reach,traffic])


def test_fair_share_baseline_respects_caps_and_totals():
    v=equal_allocation_baseline(B,CONSTRAINTS)
    assert sum(v.values())==B
    for c in CONSTRAINTS:
        assert B*c['min_pct']//100<=v[c['channel']]<=B*c['max_pct']//100
