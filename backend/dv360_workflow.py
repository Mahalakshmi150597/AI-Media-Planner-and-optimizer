"""Versioned, role-gated CH031 recommendation and simulated application workflow.
No account API write adapter exists. All values stay in the source currency.
"""
from __future__ import annotations
import uuid
from datetime import datetime,timezone
from decimal import Decimal, ROUND_HALF_UP
from .dv360_data import catalog,assessment,diagnose,snapshot,D,asfloat,DatasetError
from .service import Actor,Forbidden
from .store import Conflict,NotFound

class DomainViolation(ValueError):pass

def stamp():return datetime.now(timezone.utc).isoformat(timespec='seconds')

class DV360Workflow:
    def __init__(self,store):self.store=store
    def _key(self,ds,workspace):return 'ch031:'+workspace+':'+ds
    def state(self,actor:Actor,ds):
        if actor.role not in ('planner','reviewer','auditor','admin','campaign_manager','media_director','client_lead','ad_ops_lead'):
            raise Forbidden('Role may not access campaign intelligence')
        catalog().get(ds)
        try:return self.store.read(self._key(ds,actor.workspace),actor.workspace)
        except NotFound:
            doc={'id':self._key(ds,actor.workspace),'workspace':actor.workspace,'revision':1,'created_at':stamp(),
                 'dataset_id':ds,'recommendations':[],'audit':[],'simulation':{},'kind':'dv360'}
            try:self.store.create(doc);return doc
            except Conflict:return self.store.read(self._key(ds,actor.workspace),actor.workspace)
    def _save(self,doc):return self.store.save(doc,doc['revision'])
    def draft(self,actor:Actor,ds,line_id,as_of):
        if actor.role not in ('planner','admin'):raise Forbidden('Only planners can draft CH031 optimizations')
        dat=catalog().get(ds)
        if str(line_id) not in dat['line_index']:raise DomainViolation('Unknown line-item ID')
        day=as_of or dat['manifest']['as_of_date']
        finding=diagnose(dat,str(line_id),day)
        a=finding['assessment'];m=dat['manifest'];lines=snapshot(dat,day)['lines']
        doc=self.state(actor,ds)
        current_budgets=doc.get('simulation',{})
        if a['remaining_days']==0:action_type='EOC_REVIEW'
        elif a['quality']['status']!='VALID':action_type='TRACKING_REPAIR'
        elif a['guardrails']['status']=='BREACH':action_type='QUALITY_REVIEW'
        elif a['pace_status']=='OVER':action_type='REPACE'
        elif a['quadrant']=='Q1':action_type='MONITOR_OR_SCALE'
        elif a['quadrant']=='Q2':action_type='FIX_EFFICIENCY'
        elif a['quadrant']=='Q3':action_type='UNLOCK_DELIVERY'
        else:action_type='FIX_OR_REALLOCATE'
        budget_change=None
        # A small remaining-budget transfer is only suggested when both sides
        # are verified, eligible and within their contractual unspent balances.
        if action_type=='FIX_OR_REALLOCATE' and a['remaining_days']>5:
            receivers=[x for x in lines if x['line_id']!=a['line_id'] and x['io_id']==a['io_id'] and x['quadrant'] in ('Q1','Q3')
                       and x['quality']['status']=='VALID' and x['guardrails']['status']=='PASS' and x['remaining_budget']>0]
            if receivers:
                receiver=max(receivers,key=lambda x:x['kpi_index'] or 0)
                precision=Decimal(1) if m['currency']=='JPY' else Decimal('.01')
                from_budget=D(current_budgets.get(a['line_id'],a['budget']))
                to_budget=D(current_budgets.get(receiver['line_id'],receiver['budget']))
                actual_available=max(Decimal(0),from_budget-D(a['observed_spend']))
                amount=(actual_available*Decimal('.1')).quantize(precision,rounding=ROUND_HALF_UP)
                if amount>0 and from_budget-amount>=D(a['observed_spend']):
                    budget_change={'from_line':a['line_id'],'to_line':receiver['line_id'],'amount':str(amount),'currency':m['currency'],
                                   'before':{a['line_id']:str(from_budget),receiver['line_id']:str(to_budget)},
                                   'after':{a['line_id']:str(from_budget-amount),receiver['line_id']:str(to_budget+amount)},
                                   'constraint_notice':'Same-IO unspent transfer in simulation only; independent reviewer and live supply verification required.'}
        # Money approval levels in playbook are stated in USD. Without approved FX,
        # non-USD budgets conservatively route to a media director.
        roles=['ad_ops_lead'] if action_type=='TRACKING_REPAIR' else ['media_director']
        if budget_change and m['currency']=='USD':
            amount=D(budget_change['amount'])
            if amount<=Decimal('25000') and amount <=D(a['remaining_budget'])*Decimal('.2'):
                roles=['campaign_manager']
            elif amount>Decimal('100000'):roles=['media_director','client_lead']
            else:roles=['media_director']
        change_description=finding['recommended_action']
        rev=doc['revision']
        proposal={'id':str(uuid.uuid4()),'dataset_id':ds,'line_id':str(line_id),'line_name':a['line_name'],
                  'as_of':day,'author':actor.user_id,'created_at':stamp(),'created_revision':rev+1,
                  'status':'pending_review','type':action_type,'action':change_description,'currency':m['currency'],
                  'observed':{'pacing':a['pacing'],'kpi_index':a['kpi_index'],'quadrant':a['quadrant'],
                              'guardrails':a['guardrails'],'quality':a['quality'],'spend':a['observed_spend']},
                  'budget_change':budget_change,'approval_roles':roles,'approvals':[],
                  'evidence':finding['evidence'],'change_history':finding['changes'][-4:],
                  'projected_impact':'Not calibrated: requires human-supplied response curve and market supply evidence.',
                  'risks':['Actual future delivery is unknown','Source data is fictional','Approval is for simulation only'],
                  'data_type':'PROPOSED / NOT IMPLEMENTED','decision_note':None}
        # Supersede earlier undecided drafts: no stale optimistic approvals.
        for old in doc['recommendations']:
            if old['status']=='pending_review':old['status']='stale'
        doc['recommendations'].append(proposal)
        doc['audit'].append({'timestamp':stamp(),'actor':actor.user_id,'role':actor.role,'action':'DRAFT_CREATED',
                             'target':proposal['id'],'source_date':day,'revision_before':rev})
        result=self._save(doc)
        return {'proposal':proposal,'revision':result['revision']}
    def decide(self,actor:Actor,ds,rec_id,decision,reason,expected_revision):
        if actor.role not in ('campaign_manager','media_director','client_lead','ad_ops_lead','admin'):
            raise Forbidden('A designated independent approver is required')
        if decision not in ('approve','reject'):raise DomainViolation('Decision must be approve or reject')
        if not reason or len(reason.strip())<8:raise DomainViolation('Provide a meaningful review reason (8+ characters)')
        doc=self.state(actor,ds)
        if int(expected_revision)!=doc['revision']:raise Conflict('Stale campaign state. Refresh before deciding')
        r=next((x for x in doc['recommendations'] if x['id']==rec_id),None)
        if not r:raise NotFound('Recommendation does not exist')
        if r['status']!='pending_review':raise Conflict('Recommendation is no longer pending')
        if r['author']==actor.user_id:raise Forbidden('Four-eyes: proposer cannot approve own change')
        if actor.role!='admin' and actor.role not in r['approval_roles']:raise Forbidden('This change requires '+', '.join(r['approval_roles']))
        if actor.role=='admin' and not set(r['approval_roles']).issubset({'media_director','campaign_manager','ad_ops_lead'}):
            raise Forbidden('Admin cannot bypass mandatory dual client approval')
        approved_as=actor.role
        if actor.role=='admin':approved_as=r['approval_roles'][0]
        if any(x['role']==approved_as for x in r['approvals']):raise Conflict('Role already approved')
        r['approvals'].append({'actor':actor.user_id,'role':approved_as,'decision':decision,'reason':reason.strip(), 'timestamp':stamp()})
        if decision=='reject':r['status']='rejected'
        elif set(r['approval_roles']).issubset({x['role'] for x in r['approvals'] if x['decision']=='approve'}):
            r['status']='approved_simulation'
            if r['budget_change']:
                # Verified transfer total is exactly unchanged, and spent locked.
                b=r['budget_change'];after=b['after'];before=b['before']
                if sum((D(x) for x in before.values()),Decimal(0))!=sum((D(x) for x in after.values()),Decimal(0)):
                    raise DomainViolation('Unbalanced transfer rejected')
                dat=catalog().get(ds)
                snap=snapshot(dat,r['as_of'])
                byid={x['line_id']:x for x in snap['lines']}
                for line_id,value in after.items():
                    if D(value)<D(byid[line_id]['observed_spend']):raise DomainViolation('Proposed budget below locked historic spend')
                    current=D(doc['simulation'].get(line_id,byid[line_id]['budget']))
                    if current!=D(before[line_id]):raise Conflict('Simulation budget has changed since proposal; refresh and re-draft')
                # Independent IO conservation: no transfer may alter the approved IO budget.
                if byid[b['from_line']]['io_id']!=byid[b['to_line']]['io_id']:
                    raise DomainViolation('Cross-IO transfer requires explicit contract amendment')
                doc['simulation'].update(after)
        doc['audit'].append({'timestamp':stamp(),'actor':actor.user_id,'role':approved_as,'action':'PROPOSAL_'+decision.upper(),
                             'target':rec_id,'status':r['status'],'reason':reason[:350], 'revision_before':doc['revision']})
        result=self._save(doc)
        return {'status':r['status'],'revision':result['revision'],'proposal':r,'simulation':result['simulation']}
