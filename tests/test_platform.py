import copy
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
from evalops.schemas import RunRequest
from evalops.store import claim,finish,renew,LeaseLost,submit,get_run
from evalops.worker import run_once
from evalops.evaluators import evaluate_case,validate_policy

A={'X-API-Key':'tenant-a-secret-key-123'}
B={'X-API-Key':'tenant-b-secret-key-123'}
def post(client,payload,key='a',headers=A): return client.post('/v1/runs',json=payload,headers={**headers,'Idempotency-Key':key})

def test_full_workflow(env,baseline,candidate):
    c,s,settings=env
    assert c.get('/health/ready').status_code==200
    a=post(c,baseline,'baseline'); b=post(c,candidate,'candidate')
    assert a.status_code==b.status_code==202
    assert run_once(s,settings) and run_once(s,settings) and not run_once(s,settings)
    aid,bid=a.json()['id'],b.json()['id']
    old=c.get(f'/v1/runs/{aid}?details=true',headers=A).json(); new=c.get(f'/v1/runs/{bid}?details=true',headers=A).json()
    assert old['summary']['release_decision']=='PASS'
    assert new['summary']['release_decision']=='BLOCK'
    assert old['summary']['case_pass_rate']==1
    assert new['summary']['case_pass_rate']==pytest.approx(8/12)
    assert len(new['results'])==12
    res=c.post('/v1/comparisons',headers=A,json={'baseline_id':aid,'candidate_id':bid})
    assert res.status_code==200
    assert res.json()['regressions']==['ESG-003','ESG-007','ESG-010','ESG-011']
    assert res.json()['case_pass_rate_delta']==pytest.approx(-1/3)

def test_idempotency_and_tenant_isolation(env,baseline,candidate):
    c,s,_=env
    assert c.get('/v1/runs').status_code==401
    assert c.post('/v1/runs',json=baseline,headers=A).status_code in (400,422)
    first=post(c,baseline).json()['id']
    assert post(c,baseline).json()['id']==first
    assert post(c,candidate).status_code==409
    second=post(c,baseline,headers=B).json()['id']
    assert first!=second
    assert c.get('/v1/runs/'+first,headers=B).status_code==404
    assert c.post('/v1/comparisons',headers=B,json={'baseline_id':first,'candidate_id':second}).status_code==404
    assert [r['id'] for r in c.get('/v1/runs',headers=A).json()]==[first]

def test_invalid_policy_and_case(env,baseline):
    c,_,_=env
    bad=copy.deepcopy(baseline);bad['policy']['checks'][0]['evaluator']='unknown@1'
    assert post(c,bad).status_code==422
    bad=copy.deepcopy(baseline);bad['policy']['checks'][0]['config']={}
    assert post(c,bad).status_code==422
    bad=copy.deepcopy(baseline);bad['cases'].append(bad['cases'][0])
    assert post(c,bad).status_code==422

def test_missing_and_numeric_type(baseline):
    request=RunRequest.model_validate(baseline); validate_policy(request.policy)
    case=request.cases[0];case.actual['value']=True;case.actual.pop('unit');case.actual['evidence']['text']='fabricated'
    result=evaluate_case(case,request.policy); checks={c['id']:c['passed'] for c in result['checks']}
    assert not checks['value'] and not checks['unit'] and not checks['complete'] and not checks['citation']

def test_lease_recovery_and_fencing(env,baseline):
    c,s,_=env
    rid=post(c,baseline).json()['id'];now=time.time()+1
    first=claim(s,10,3,now=now); assert first.id==rid
    assert claim(s,10,3,now=now+1) is None
    renew(s,rid,first.lease_token,10,now=now+5)
    assert claim(s,10,3,now=now+11) is None
    second=claim(s,10,3,now=now+16); assert second.attempts==2
    with pytest.raises(LeaseLost): finish(s,rid,first.lease_token,result={},now=now+17)
    with pytest.raises(LeaseLost): renew(s,rid,first.lease_token,10,now=now+17)
    finish(s,rid,second.lease_token,error='test_error',attempts=2,max_attempts=3,now=now+17)
    assert claim(s,10,3,now=now+18) is None
    third=claim(s,10,3,now=now+22); assert third.attempts==3
    assert claim(s,10,3,now=now+33) is None
    assert get_run(s,'tenant-a',rid).status=='FAILED'

def test_comparison_requires_matching_snapshots(env,baseline):
    c,s,settings=env
    a=post(c,baseline,'a').json()['id']; changed=copy.deepcopy(baseline);changed['cases'][0]['expected']['value']+=1
    b=post(c,changed,'b').json()['id']; assert run_once(s,settings) and run_once(s,settings)
    assert c.post('/v1/comparisons',headers=A,json={'baseline_id':a,'candidate_id':b}).status_code==409

def test_concurrent_claim_one_owner(env,baseline):
    c,s,_=env; rid=post(c,baseline).json()['id']
    with ThreadPoolExecutor(max_workers=4) as pool: jobs=list(pool.map(lambda _:claim(s,30,3),range(4)))
    assert [j.id for j in jobs if j is not None]==[rid]

def test_concurrent_idempotency(env,baseline):
    _,s,_=env; req=RunRequest.model_validate(baseline)
    with ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(lambda _:submit(s,'tenant-a','concurrent',req),range(4)))
    assert len({r.id for r in rows})==1

def test_body_limit_and_validation_redaction(env):
    c,_,_=env
    assert c.post('/v1/runs',content=b'x'*(5*1024*1024+1),headers=A).status_code==413
    response=c.post('/v1/runs',json={'private':'sensitive-value'},headers=A)
    assert response.status_code==422 and 'sensitive-value' not in response.text
    assert c.get('/metrics',headers=A).status_code==404
    assert c.get('/v1/runs',headers=A).headers['cache-control']=='no-store'

def test_case_artifact_isolation(env,baseline):
    c,_,_=env; rid=post(c,baseline).json()['id']
    path=f'/v1/runs/{rid}/cases/ESG-001'
    assert c.get(path,headers=A).json()['expected']['value']==12500
    assert c.get(path,headers=B).status_code==404
    assert c.get(f'/v1/runs/{rid}/cases/unknown',headers=A).status_code==404

def test_custom_plugin(monkeypatch,baseline):
    from evalops.evaluators import load_plugins,REGISTRY
    monkeypatch.setenv('EVALOPS_PLUGIN_MODULES','evalops.plugins.banking');load_plugins()
    req=RunRequest.model_validate(baseline);case=req.cases[0]
    case.actual['final_state']={'balance':100};case.expected['final_state']={'balance':100}
    plugin=REGISTRY['banking_state@1']; cfg=plugin.config_model.model_validate({})
    assert plugin.fn(case,cfg).passed
    case.actual['final_state']['balance']=99
    assert not plugin.fn(case,cfg).passed
