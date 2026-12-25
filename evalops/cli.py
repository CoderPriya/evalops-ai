import argparse
import json
import os
import time
import uuid
from pathlib import Path
import httpx

def main():
    p=argparse.ArgumentParser(description='Submit evaluation artifacts and enforce release gates')
    p.add_argument('--url',default=os.getenv('EVALOPS_URL','http://127.0.0.1:8080'))
    p.add_argument('--timeout',type=float,default=120)
    sub=p.add_subparsers(dest='action',required=True)
    run=sub.add_parser('run'); run.add_argument('file',type=Path); run.add_argument('--idempotency-key',default=None); run.add_argument('--enforce',action='store_true')
    cmp=sub.add_parser('compare'); cmp.add_argument('baseline_id'); cmp.add_argument('candidate_id')
    args=p.parse_args(); key=os.getenv('EVALOPS_API_KEY')
    if not key: p.error('Set EVALOPS_API_KEY')
    try:
        with httpx.Client(base_url=args.url,headers={'X-API-Key':key},timeout=15) as client:
            if args.action=='run':
                res=client.post('/v1/runs',json=json.loads(args.file.read_text()),headers={'Idempotency-Key':args.idempotency_key or str(uuid.uuid4())}); res.raise_for_status(); result=res.json()
                deadline=time.monotonic()+args.timeout
                while result['status'] not in ('COMPLETED','FAILED'):
                    if time.monotonic()>=deadline: raise TimeoutError(f"Run {result['id']} still pending")
                    time.sleep(.5); res=client.get('/v1/runs/'+result['id']); res.raise_for_status(); result=res.json()
                print(json.dumps(result,indent=2))
                if result['status']=='FAILED' or (args.enforce and result['summary']['release_decision']!='PASS'): raise SystemExit(1)
            else:
                res=client.post('/v1/comparisons',json={'baseline_id':args.baseline_id,'candidate_id':args.candidate_id}); res.raise_for_status(); print(json.dumps(res.json(),indent=2))
    except (httpx.HTTPError,TimeoutError,ValueError,OSError) as exc:
        p.exit(2,f'Error: {exc}\n')

if __name__=='__main__': main()
