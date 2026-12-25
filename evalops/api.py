import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, Depends, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from .config import Settings
from .db import make_engine, make_sessions
from .schemas import RunRequest, CompareRequest
from .evaluators import validate_policy, load_plugins
from .store import submit, get_run, list_runs, serialize, compare, Conflict

class RequestLimit:
    """Bound buffered POST request bodies, including chunked uploads."""
    def __init__(self, app, max_bytes): self.app, self.max_bytes=app,max_bytes
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope.get('method')!='POST':
            return await self.app(scope,receive,send)
        body=bytearray()
        while True:
            msg=await receive()
            if msg['type']=='http.disconnect': return
            chunk=msg.get('body',b'')
            if len(body)+len(chunk)>self.max_bytes:
                return await JSONResponse({'detail':'Request body too large'},status_code=413)(scope,receive,send)
            body.extend(chunk)
            if not msg.get('more_body',False): break
        sent=False
        async def replay():
            nonlocal sent
            if not sent:
                sent=True
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()
        await self.app(scope,replay,send)

SUBMISSIONS=Counter('evalops_submission_requests','Accepted submission requests (including idempotent replays)')

def create_app(settings=None):
    settings=settings or Settings()
    load_plugins()
    engine=make_engine(settings.database_url); sessions=make_sessions(engine)
    @asynccontextmanager
    async def lifespan(app):
        if not settings.api_keys: raise RuntimeError('Configure EVALOPS_API_KEYS before starting the API')
        yield
        engine.dispose()
    app=FastAPI(title='EvalOps AI',version='0.1.0',lifespan=lifespan)
    app.add_middleware(RequestLimit,max_bytes=settings.max_body_bytes)
    app.state.sessions=sessions
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request,exc):
        # Never echo uploaded document or model-output values in validation errors.
        return JSONResponse({'detail':'Request validation failed'},status_code=422)
    @app.middleware('http')
    async def no_cache(request,call_next):
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        return response
    def tenant(x_api_key: Annotated[str | None, Header()]=None):
        if x_api_key:
            for key,value in settings.api_keys.items():
                if secrets.compare_digest(x_api_key.encode(),key.encode()): return value
        raise HTTPException(401,'Invalid API key')
    def find(t,run_id):
        row=get_run(sessions,t,run_id)
        if row is None: raise HTTPException(404,'Run not found')
        return row
    @app.get('/health/live')
    def live(): return {'status':'ok'}
    @app.get('/health/ready')
    def ready():
        try:
            with engine.connect() as conn: conn.execute(text('SELECT id FROM runs LIMIT 1'))
        except Exception: raise HTTPException(503,'Database not ready')
        return {'status':'ready'}
    @app.get('/metrics',include_in_schema=False)
    def metrics(x_metrics_key: Annotated[str | None, Header()]=None):
        if not settings.metrics_key: raise HTTPException(404,'Metrics disabled')
        if not x_metrics_key or not secrets.compare_digest(x_metrics_key.encode(),settings.metrics_key.encode()): raise HTTPException(401,'Invalid metrics key')
        return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
    @app.get('/',response_class=HTMLResponse,include_in_schema=False)
    def dashboard():
        return HTMLResponse(Path(__file__).with_name('dashboard.html').read_text(),headers={'Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",'Cache-Control':'no-store'})
    @app.post('/v1/runs',status_code=202)
    def create_run(req:RunRequest,t:str=Depends(tenant),idempotency_key:Annotated[str,Header(min_length=1,max_length=120)]=''):
        if not idempotency_key: raise HTTPException(400,'Idempotency-Key header is required')
        try:
            validate_policy(req.policy)
            run=submit(sessions,t,idempotency_key,req)
        except Conflict as exc: raise HTTPException(409,str(exc))
        except ValueError: raise HTTPException(422,'Invalid policy configuration or non-finite JSON value')
        SUBMISSIONS.inc()
        return serialize(run)
    @app.get('/v1/runs')
    def runs(t:str=Depends(tenant),limit:int=Query(50,ge=1,le=200)):
        return [serialize(r) for r in list_runs(sessions,t,limit)]
    @app.get('/v1/runs/{run_id}')
    def run(run_id:str,t:str=Depends(tenant),details:bool=False): return serialize(find(t,run_id),details)
    @app.get('/v1/runs/{run_id}/cases/{case_id}')
    def case_artifact(run_id:str,case_id:str,t:str=Depends(tenant)):
        row=find(t,run_id)
        case=next((c for c in row.payload['cases'] if c['id']==case_id),None)
        if case is None: raise HTTPException(404,'Case not found')
        return case
    @app.post('/v1/comparisons')
    def comparison(req:CompareRequest,t:str=Depends(tenant)):
        try: return compare(find(t,req.baseline_id),find(t,req.candidate_id))
        except Conflict as exc: raise HTTPException(409,str(exc))
    return app

app=create_app()
