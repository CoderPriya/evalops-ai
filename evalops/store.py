"""Transactional job store with lease fencing and tenant-scoped idempotency."""
import hashlib
import json
import time
from uuid import uuid4
from sqlalchemy import select, update, and_, or_
from sqlalchemy.exc import IntegrityError
from .db import Run
from .schemas import RunRequest

class Conflict(Exception): pass
class LeaseLost(Exception): pass

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def submit(sessions, tenant, key, req: RunRequest):
    payload = req.model_dump(mode="json")
    request_hash = digest(payload)
    dataset_hash = digest({"name":req.dataset,"version":req.dataset_version,"cases":sorted([c.model_dump(mode='json',exclude={'actual'}) for c in req.cases],key=lambda c:c['id'])})
    with sessions() as s:
        existing = s.scalar(select(Run).where(Run.tenant==tenant,Run.idempotency_key==key))
        if existing:
            if existing.request_hash != request_hash: raise Conflict("Idempotency key already used for different request")
            return existing
        now = time.time()
        run = Run(id=str(uuid4()),tenant=tenant,idempotency_key=key,request_hash=request_hash,dataset_hash=dataset_hash,policy_hash=digest(payload['policy']),payload=payload,status='QUEUED',attempts=0,available_at=now,created_at=now)
        s.add(run)
        try: s.commit()
        except IntegrityError:
            s.rollback()
            existing = s.scalar(select(Run).where(Run.tenant==tenant,Run.idempotency_key==key))
            if existing is None: raise
            if existing.request_hash != request_hash: raise Conflict("Idempotency key already used for different request")
            return existing
        return run

def get_run(sessions,tenant,run_id):
    with sessions() as s: return s.scalar(select(Run).where(Run.id==run_id,Run.tenant==tenant))

def list_runs(sessions,tenant,limit=50):
    with sessions() as s: return list(s.scalars(select(Run).where(Run.tenant==tenant).order_by(Run.created_at.desc()).limit(limit)))

def eligible(now):
    return or_(and_(Run.status=='QUEUED',Run.available_at<=now),and_(Run.status=='RUNNING',Run.lease_until<=now))

def claim(sessions,lease_seconds,max_attempts,now=None):
    now = time.time() if now is None else now
    with sessions.begin() as s:
        s.execute(update(Run).where(eligible(now),Run.attempts>=max_attempts).values(status='FAILED',error='attempts_exhausted',finished_at=now,lease_until=None,lease_token=None))
        query = select(Run.id).where(eligible(now),Run.attempts<max_attempts).order_by(Run.available_at,Run.created_at).limit(1)
        if s.bind.dialect.name == 'postgresql': query=query.with_for_update(skip_locked=True)
        run_id=s.scalar(query)
        if not run_id: return None
        token=str(uuid4())
        changed=s.execute(update(Run).where(Run.id==run_id,eligible(now),Run.attempts<max_attempts).values(status='RUNNING',attempts=Run.attempts+1,lease_token=token,lease_until=now+lease_seconds,error=None))
        if changed.rowcount != 1: return None
        return s.get(Run,run_id)

def renew(sessions,run_id,token,lease_seconds,now=None):
    now=time.time() if now is None else now
    with sessions.begin() as s:
        result=s.execute(update(Run).where(Run.id==run_id,Run.status=='RUNNING',Run.lease_token==token,Run.lease_until>now).values(lease_until=now+lease_seconds))
        if result.rowcount!=1: raise LeaseLost(run_id)

def finish(sessions,run_id,token,*,result=None,error=None,attempts=1,max_attempts=3,now=None):
    now=time.time() if now is None else now
    if result is not None:
        values=dict(status='COMPLETED',result=result,finished_at=now,error=None)
    elif attempts>=max_attempts:
        values=dict(status='FAILED',error=error,finished_at=now)
    else:
        values=dict(status='QUEUED',error=error,available_at=now+min(60,2**attempts))
    with sessions.begin() as s:
        changed=s.execute(update(Run).where(Run.id==run_id,Run.status=='RUNNING',Run.lease_token==token,Run.lease_until>now).values(**values,lease_token=None,lease_until=None))
        if changed.rowcount!=1: raise LeaseLost(run_id)

def serialize(run,details=False):
    obj={"id":run.id,"name":run.payload['name'],"candidate":run.payload['candidate'],"dataset":run.payload['dataset'],"dataset_version":run.payload['dataset_version'],"dataset_hash":run.dataset_hash,"policy_hash":run.policy_hash,"policy_version":run.payload['policy']['version'],"status":run.status,"attempts":run.attempts,"created_at":run.created_at,"finished_at":run.finished_at,"error":run.error,"summary":run.result['summary'] if run.result else None}
    if details and run.result: obj['results']=run.result['cases']
    return obj

def compare(a,b):
    if a.status!='COMPLETED' or b.status!='COMPLETED': raise Conflict("Both runs must be completed")
    if a.dataset_hash!=b.dataset_hash or a.policy_hash!=b.policy_hash: raise Conflict("Dataset and policy snapshots must match")
    old={c['case_id']:c for c in a.result['cases']}; new={c['case_id']:c for c in b.result['cases']}
    regressions=sorted(k for k in old if old[k]['passed'] and not new[k]['passed'])
    improvements=sorted(k for k in old if not old[k]['passed'] and new[k]['passed'])
    check_regressions=[{"case_id":k,"check_id":c['id']} for k in sorted(old) for c,d in zip(old[k]['checks'],new[k]['checks']) if c['passed'] and not d['passed']]
    return {"baseline_id":a.id,"candidate_id":b.id,"case_pass_rate_delta":b.result['summary']['case_pass_rate']-a.result['summary']['case_pass_rate'],"regressions":regressions,"improvements":improvements,"check_regressions":check_regressions,"candidate_release_decision":b.result['summary']['release_decision']}
