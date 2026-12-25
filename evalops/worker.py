import logging
import signal
import time
from .config import Settings
from .db import make_engine, make_sessions
from .schemas import RunRequest
from .evaluators import evaluate_case, summarize, load_plugins
from .store import claim, renew, finish, LeaseLost

log=logging.getLogger('evalops.worker')

def run_once(sessions, settings):
    job=claim(sessions,settings.lease_seconds,settings.max_attempts)
    if job is None: return False
    try:
        request=RunRequest.model_validate(job.payload)
        results=[]
        for case in request.cases:
            renew(sessions,job.id,job.lease_token,settings.lease_seconds)
            results.append(evaluate_case(case,request.policy))
        finish(sessions,job.id,job.lease_token,result={'summary':summarize(results,request.policy),'cases':results})
        log.info('run_completed id=%s attempt=%s',job.id,job.attempts)
    except LeaseLost:
        log.warning('lease_lost id=%s',job.id)
    except Exception as exc:
        # Do not log exception text: plugins may contain sensitive data.
        log.error('evaluation_error id=%s type=%s',job.id,type(exc).__name__)
        try: finish(sessions,job.id,job.lease_token,error='evaluation_error',attempts=job.attempts,max_attempts=settings.max_attempts)
        except LeaseLost: log.warning('lease_lost id=%s',job.id)
    return True

def main():
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(name)s %(message)s')
    load_plugins()
    settings=Settings(); engine=make_engine(settings.database_url); sessions=make_sessions(engine)
    stopped=False
    def stop(*_):
        nonlocal stopped
        stopped=True
    signal.signal(signal.SIGINT,stop); signal.signal(signal.SIGTERM,stop)
    try:
        while not stopped:
            try:
                if not run_once(sessions,settings): time.sleep(settings.poll_seconds)
            except Exception as exc:
                log.error('worker_loop_error type=%s',type(exc).__name__)
                time.sleep(min(10,settings.poll_seconds*2))
    finally: engine.dispose()

if __name__=='__main__': main()
