"""Synthetic, independently specified gold records; no external data or LLM required.

A deterministic extraction adapter gives a reproducible baseline. Candidate v2
contains controlled defects to verify regression detection; replace extract()
with your real agent and keep the same gold records and input contract.
"""
import json
import re
from pathlib import Path

GOLD = [
    ('scope_1_emissions',12500,'tCO2e',2025),('scope_2_emissions',4200,'tCO2e',2025),
    ('scope_3_emissions',84000,'tCO2e',2025),('employees',740,'people',2025),
    ('scope_1_emissions',825,'tCO2e',2024),('scope_2_emissions',1700,'tCO2e',2024),
    ('employees',1220,'people',2024),('scope_3_emissions',213000,'tCO2e',2024),
    ('scope_1_emissions',0,'tCO2e',2025),('scope_2_emissions',56,'tCO2e',2025),
    ('employees',320,'people',2025),('scope_3_emissions',12000,'tCO2e',2025),
]

def extract(inp):
    """Example adapter, not a general ESG extraction system."""
    for page, text in inp['source_pages'].items():
        for line in text.splitlines():
            match=re.fullmatch(r'([a-z_0-9]+) \| FY (\d+) \| ([\d,]+) \| (\w+)',line)
            if match and match[1]==inp['metric'] and int(match[2])==inp['year']:
                return {'metric':match[1],'year':int(match[2]),'value':int(match[3].replace(',','')),'unit':match[4], 'evidence':{'page':int(page),'document':inp['document'],'text':line},'tools':['read_document']}
    return {'tools':['read_document']}

def build(candidate=False):
    cases=[]
    for i,(metric,value,unit,year) in enumerate(GOLD):
        doc=f'synthetic-report-{i+1:02d}.pdf'; page=3+i
        line=f'{metric} | FY {year} | {value:,} | {unit}'
        inp={'metric':metric,'year':year,'document':doc,'source_pages':{'1':'Synthetic report. All figures fictional.',str(page):f'{metric} | FY {year-1} | {value+10:,} | {unit}\n{line}'}}
        expected={'metric':metric,'year':year,'value':value,'unit':unit,'evidence':{'page':page,'document':doc,'text':line}}
        actual=extract(inp)
        if candidate and i==2: actual['value']*=1000  # unit conversion bug
        if candidate and i==6: actual['evidence']['page']=1  # false citation
        if candidate and i==9: actual['tools'].append('unapproved_export')  # policy violation
        if candidate and i==10: actual.pop('unit')
        cases.append({'id':f'ESG-{i+1:03d}','input':inp,'expected':expected,'actual':actual,'metadata':{'synthetic':True}})
    policy={'name':'ESG production gate (illustrative)','version':'1.0.0','min_case_pass_rate':0.9,'checks':[
        {'id':'metric','evaluator':'exact@1','config':{'path':'metric'}},
        {'id':'year','evaluator':'exact@1','config':{'path':'year'}},
        {'id':'value','evaluator':'numeric@1','config':{'path':'value','rel_tol':0.001},'min_pass_rate':0.95},
        {'id':'unit','evaluator':'exact@1','config':{'path':'unit'}},
        {'id':'complete','evaluator':'required@1','config':{'paths':['metric','year','value','unit','evidence.text','evidence.page','evidence.document']}},
        {'id':'citation','evaluator':'evidence@1','config':{},'critical':True},
        {'id':'tools','evaluator':'allowed_tools@1','config':{'path':'tools','allowed':['read_document']},'critical':True}]}
    return {'name':'ESG controlled regression' if candidate else 'ESG reference baseline','dataset':'synthetic-esg','dataset_version':'1.0.0','candidate':'extractor-v2' if candidate else 'extractor-v1','policy':policy,'cases':cases}

if __name__=='__main__':
    for candidate,name in [(False,'baseline.json'),(True,'candidate.json')]:
        Path(__file__).with_name(name).write_text(json.dumps(build(candidate),indent=2)+'\n')
