import subprocess,sys
import os, tempfile
from pathlib import Path
os.environ['DATABASE_URL']=os.environ.get('R1_TEST_DATABASE_URL','sqlite:///'+str(Path(tempfile.mkdtemp())/'test.db'))
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,update,func
from services.api.main import app,ph
from packages.polymind_core.store import *
from packages.polymind_core.runtime import claim,step,parse_one,work_once

@pytest.fixture(scope='module',autouse=True)
def db():
    initialize()
    yield
    M.drop_all(engine)

def client():
    c=TestClient(app,headers={'X-PolyMind-Client':'r1'});email=uid()+'@example.invalid';pw='test-only-password'
    with tx() as db:db.execute(insert(users).values(id=uid(),email=email,password=ph.hash(pw)))
    assert c.post('/api/v1/auth/login',json={'email':email,'password':pw}).status_code==204
    return c
P='/api/v1'
def new(c,**kw):
    cfg=c.get(P+'/fixture/config').json();cfg.update(kw);r=c.post(P+'/sessions',json=cfg);assert r.status_code==201,r.text;return r.json()['session_id']
def start(c,sid,**kw):
    body={'idempotency_key':uid(),'expected_session_version':1,**kw};r=c.post(P+f'/sessions/{sid}/runs',json=body);assert r.status_code==202,r.text;return r.json()['run_id'],body

def test_contract_and_csrf():
    c=client();cfg=c.get(P+'/fixture/config').json();bad=dict(cfg,unknown='no');assert c.post(P+'/sessions',json=bad).status_code==422
    cfg['decision_contract']['criteria'][0]['weight_bp']=9999;assert c.post(P+'/sessions',json=cfg).status_code==422
    assert TestClient(app).post(P+'/auth/login',json={}).status_code==403

def test_end_to_end_and_barrier():
    c=client();sid=new(c);r=c.post(P+f'/sessions/{sid}/sources',files={'file':('test.md',b'# synthetic\nFixture evidence','text/markdown')});assert r.status_code==202,r.text
    src=r.json()['source_id'];assert parse_one();assert c.get(P+f'/sessions/{sid}/sources').json()['items'][0]['parse_status']=='READY';assert c.get(P+f'/sessions/{sid}/sources/{src}/content').json()['chunks'][1]['start']==2
    rid,body=start(c,sid);assert c.post(P+f'/sessions/{sid}/runs',json=body).json()['run_id']==rid
    assert c.post(P+f'/sessions/{sid}/runs',json={**body,'expected_session_version':2}).status_code==409
    w=uid();assert claim(w)==(rid,1);step(rid,1,w);step(rid,1,w)
    assert c.get(P+f'/runs/{rid}/messages').json()['items']==[]
    step(rid,1,w);assert len(c.get(P+f'/runs/{rid}/messages').json()['items'])==3
    step(rid,1,w);assert c.get(P+f'/runs/{rid}').json()['state']=='COMPLETED';rep=c.get(P+f'/runs/{rid}/report').json();assert rep['recommendation']['status']=='insufficient' and 'FIXTURE' in rep['limitations'][0]
    assert 'FIXTURE' in c.get(P+f'/runs/{rid}/report.md').text
    with tx() as db:
        rows=db.execute(select(events).where(events.c.run_id==rid).order_by(events.c.seq)).mappings().all();assert [x['seq'] for x in rows]==list(range(1,len(rows)+1));assert len([x for x in rows if read(x)['type']=='opinion.barrier_released'])==1
    other=client();assert other.get(P+f'/sessions/{sid}').status_code==404;assert other.get(P+f'/runs/{rid}/report').status_code==404;assert other.get(P+f'/sessions/{sid}/sources/{src}/content').status_code==404
    assert c.delete(P+f'/sessions/{sid}/sources/{src}').status_code==204;assert c.get(P+f'/runs/{rid}/report').status_code==404

def test_recovery_and_fence():
    c=client();sid=new(c);rid,_=start(c,sid);w1,w2=uid(),uid();assert claim(w1)==(rid,1);step(rid,1,w1)
    with pytest.raises(RuntimeError,match='injected crash'):step(rid,1,w1,crash_after_commit=True)
    with tx() as db:db.execute(update(runs).where(runs.c.id==rid).values(lease_until=0))
    assert claim(w2)==(rid,2)
    with pytest.raises(StaleLease):save_checkpoint(rid,1,w1,{'cursor':'old'})
    with pytest.raises(StaleLease):step(rid,1,w1)
    step(rid,2,w2);step(rid,2,w2)
    with tx() as db:
        assert db.scalar(select(func.count()).select_from(artifacts).where(artifacts.c.run_id==rid))==3
        assert db.scalar(select(func.count()).select_from(journal).where(journal.c.run_id==rid,journal.c.id==stable(rid,'independent_execute')))==1
    assert c.get(P+f'/runs/{rid}').json()['usage']['calls']==3

def test_budget_partial():
    c=client();cfg=c.get(P+'/fixture/config').json();cfg['budget']['max_calls']=2;sid=new(c,budget=cfg['budget']);rid,_=start(c,sid);assert work_once(uid());r=c.get(P+f'/runs/{rid}').json();assert r['state']=='STOPPED';assert c.get(P+f'/runs/{rid}/report').json()['partial'] is True

def test_parsers():
    from packages.polymind_core.runtime import parse_bytes
    import fitz
    from docx import Document
    from io import BytesIO
    assert parse_bytes('test.txt',b'hello')[0]=='READY'
    d=fitz.open();p=d.new_page();p.insert_text((72,72),'Fixture PDF');b=d.tobytes();d.close();assert parse_bytes('test.pdf',b)[1][0]['kind']=='page'
    d=fitz.open();d.new_page();b=d.tobytes();d.close();assert parse_bytes('scan.pdf',b)[0]=='FAILED_NEEDS_OCR'
    d=Document();d.add_paragraph('Fixture paragraph');b=BytesIO();d.save(b);assert parse_bytes('test.docx',b.getvalue())[1][0]['kind']=='paragraph'
    with pytest.raises(Exception):parse_bytes('bad.docx',b'not zip')

def test_logout():
    c=client();assert c.post(P+'/auth/logout').status_code==204;assert c.get(P+'/sessions').status_code==401
def test_worker_process():
    c=client();sid=new(c);rid,_=start(c,sid)
    subprocess.run([sys.executable,'-c','from packages.polymind_core.runtime import work_once; from packages.polymind_core.store import uid; assert work_once(uid())'],check=True,timeout=30,env=os.environ.copy())
    assert c.get(P+f'/runs/{rid}').json()['state']=='COMPLETED'
    assert len(c.get(P+f'/runs/{rid}/messages').json()['items'])==3
