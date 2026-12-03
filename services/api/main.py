"""Loopback-only R1 candidate API. No production auth or model endpoints."""
import os, secrets, hashlib, time
from pathlib import Path
from fastapi import FastAPI, Request, Response, HTTPException, UploadFile, File, Depends
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from argon2 import PasswordHasher
from sqlalchemy import select,insert,update,delete,func
from packages.polymind_core.store import *
from packages.polymind_core.contracts import *
from packages.polymind_core.runtime import binding,config_allowed,label,usage

app=FastAPI(title='PolyMind R1 candidate',version='0.1.0-r1-candidate')
ph=PasswordHasher();API='/api/v1';COOKIE='polymind_session'
def token_hash(t):return hashlib.sha256(t.encode()).hexdigest()
def fail(code,msg):raise HTTPException(code,msg)
@app.exception_handler(HTTPException)
async def errors(request,exc):return JSONResponse({'error':{'code':{401:'UNAUTHENTICATED',404:'RESOURCE_NOT_FOUND',409:'CONFLICT',422:'INPUT_VALIDATION_ERROR',413:'SOURCE_TOO_LARGE',429:'BUDGET_OR_RATE_LIMIT'}.get(exc.status_code,'REQUEST_REJECTED'),'message':str(exc.detail),'retryable':exc.status_code==409,'request_id':uid(),'details':{}}},status_code=exc.status_code)
@app.exception_handler(RequestValidationError)
async def invalid(request,exc):return JSONResponse({'error':{'code':'INPUT_VALIDATION_ERROR','message':'Invalid request fields','retryable':False,'request_id':uid(),'details':{}}},status_code=422)
@app.middleware('http')
async def csrf(request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('X-PolyMind-Client')!='r1':return JSONResponse({'error':'missing CSRF header'},403)
    return await call_next(request)
def owner(request:Request):
    token=request.cookies.get(COOKIE,'')
    if not token:fail(401,'Login required')
    with tx() as c:
        row=one(c,select(logins).where(logins.c.token_hash==token_hash(token),logins.c.expires>time.time()))
        if not row:fail(401,'Login required')
        return row['owner']
def own_session(c,sid,oid,lock=False):
    q=select(sessions).where(sessions.c.id==sid,sessions.c.owner==oid,sessions.c.deleted==0);s=one(c,q.with_for_update() if lock else q)
    if not s:fail(404,'Not found')
    return s
def own_run(c,rid,oid):
    r=one(c,select(runs).join(sessions).where(runs.c.id==rid,sessions.c.owner==oid,sessions.c.deleted==0))
    if not r:fail(404,'Not found')
    # Conservative R1 revocation: deny entire derived run when any snapshot source revoked.
    ids=read(r)['sources']
    if ids and c.scalar(select(func.count()).select_from(sources).where(sources.c.id.in_(ids),sources.c.status=='REVOKED')):fail(404,'Source revoked')
    return r
def session_view(s):
    d=read(s);return dict(session_id=s['id'],version=s['version'],status='READY',topic=d['config']['topic'],created_at=d['created_at'],config=d['config'])
def run_view(r):
    d=read(r);state=r['state'];return dict(run_id=r['id'],session_id=r['session_id'],parent_run_id=None,state=state,run_version=r['version'],stage='DONE' if r['cursor']=='done' else 'INITIALIZE' if state=='QUEUED' else 'INDEPENDENT' if r['cursor']!='finalize' else 'FINALIZE',round_no=0,batch_no=0,context_version=0,plan_version=None,contract_version='1.0.0',graph_version='1.0.0',as_of_seq=r['seq'],stop_reason='BUDGET' if state=='STOPPED' else 'INSUFFICIENT_AGENTS' if state=='FAILED_FINAL' else None,usage=usage(d.get('calls',0)))
def source_view(s):return dict(source_id=s['id'],session_id=s['session_id'],version=1,filename=s['filename'],sha256=s['sha'],parse_status=s['status'],error_code=read(s).get('error'),label=label([s['id']]))
def active(c,sid):return bool(c.scalar(select(func.count()).select_from(runs).where(runs.c.session_id==sid,runs.c.state.in_(['QUEUED','RUNNING','WAITING_INPUT']))))
@app.get('/health/live')
def live():return {'status':'ok'}
@app.get('/health/ready')
def ready():
    with tx() as c:c.execute(select(users.c.id).limit(1))
    return {'status':'ok','mode':'R1_FIXTURE_CANDIDATE'}
@app.post(API+'/auth/login',status_code=204)
def login(data:LoginRequest,response:Response):
    with tx() as c:
        u=one(c,select(users).where(users.c.email==data.email.lower()))
        try:ok=u and ph.verify(u['password'],data.password)
        except Exception:ok=False
        if not ok:fail(401,'Invalid credentials')
        t=secrets.token_urlsafe(32);c.execute(insert(logins).values(token_hash=token_hash(t),owner=u['id'],expires=time.time()+3600*8))
    response.set_cookie(COOKIE,t,httponly=True,samesite='strict',secure=os.getenv('COOKIE_SECURE')=='1',max_age=28800);return None
@app.post(API+'/auth/logout',status_code=204)
def logout(request:Request,response:Response):
    with tx() as c:c.execute(delete(logins).where(logins.c.token_hash==token_hash(request.cookies.get(COOKIE,''))))
    response.delete_cookie(COOKIE);return None
@app.get(API+'/fixture/config')
def fixture_config(oid=Depends(owner)):
    return dict(topic='比较两种验证路径',prompt='比较完整实施与轻量试点的验证成本和风险，保留待验证假设。',goal='decision',source_mode='uploads_only',egress_policy='local_only',decision_contract=dict(version=1,objective='比较验证路径',hard_constraints=[],criteria=[dict(criterion_id=uid(),name='可行性',weight_bp=10000,anchors={str(i):f'等级{i}' for i in range(6)})],min_evidence_policy='key_claims_supported'),model_bindings=[binding(oid,r) for r in ROLES],budget=dict(max_rounds=2,max_calls=40,max_tools=0,max_tokens=100000,max_active_sec=900,max_cloud_cost_micros=None),approved_connection_ids=[stable(oid,'fake')])
@app.post(API+'/sessions',status_code=201)
def create_session(data:SessionCreate,oid=Depends(owner)):
    cfg=data.model_dump();sid=uid()
    if not config_allowed(cfg,oid):fail(422,'R1 supports only authorized local fixture binding')
    with tx() as c:
        c.execute(insert(sessions).values(id=sid,owner=oid,version=1,deleted=0,data=dumps({'config':cfg,'created_at':utc()})));return session_view(own_session(c,sid,oid))
@app.get(API+'/sessions')
def list_sessions(oid=Depends(owner)):
    with tx() as c:return {'items':[session_view(s) for s in c.execute(select(sessions).where(sessions.c.owner==oid,sessions.c.deleted==0).order_by(sessions.c.id).limit(100)).mappings()],'next_cursor':None}
@app.get(API+'/sessions/{sid}')
def get_session(sid:str,oid=Depends(owner)):
    with tx() as c:return session_view(own_session(c,sid,oid))
@app.patch(API+'/sessions/{sid}')
def patch_session(sid:str,data:SessionUpdate,oid=Depends(owner)):
    cfg=data.config.model_dump()
    if not config_allowed(cfg,oid):fail(422,'Unsupported binding')
    with tx() as c:
        s=own_session(c,sid,oid,True)
        if s['version']!=data.expected_version or active(c,sid):fail(409,'Version or active run conflict')
        d=read(s);d['config']=cfg;c.execute(update(sessions).where(sessions.c.id==sid).values(version=s['version']+1,data=dumps(d)));return session_view(own_session(c,sid,oid))
@app.delete(API+'/sessions/{sid}',status_code=204)
def remove_session(sid:str,oid=Depends(owner)):
    with tx() as c:
        own_session(c,sid,oid,True)
        if active(c,sid):fail(409,'R1 cannot delete active session; stop control is R3')
        c.execute(update(sessions).where(sessions.c.id==sid).values(deleted=1));c.execute(update(sources).where(sources.c.session_id==sid).values(status='REVOKED',raw=None,data=dumps({'chunks':[],'error':None})))
@app.post(API+'/sessions/{sid}/sources',status_code=202)
async def upload(sid:str,file:UploadFile=File(...),oid=Depends(owner)):
    b=await file.read(20*1024*1024+1);name=Path(file.filename or '').name
    if len(b)>20*1024*1024:fail(413,'20 MiB limit')
    if not name or len(name)>255 or Path(name).suffix.lower() not in ('.txt','.md','.pdf','.docx'):fail(422,'Unsupported filename')
    h=hashlib.sha256(b).hexdigest();src=uid()
    with tx() as c:
        own_session(c,sid,oid,True)
        if active(c,sid):fail(409,'Append to active run is R3')
        old=one(c,select(sources).where(sources.c.session_id==sid,sources.c.sha==h))
        if old:
            if old['status']=='REVOKED':fail(409,'Source revoked')
            return source_view(old)
        if c.scalar(select(func.count()).select_from(sources).where(sources.c.session_id==sid,sources.c.status!='REVOKED'))>=10:fail(422,'10 source limit')
        c.execute(insert(sources).values(id=src,session_id=sid,sha=h,status='PENDING',filename=name,raw=b,data=dumps({'chunks':[],'error':None})));return source_view(one(c,select(sources).where(sources.c.id==src)))
@app.get(API+'/sessions/{sid}/sources')
def list_sources(sid:str,oid=Depends(owner)):
    with tx() as c:
        own_session(c,sid,oid);return {'items':[source_view(s) for s in c.execute(select(sources).where(sources.c.session_id==sid,sources.c.status!='REVOKED')).mappings()],'next_cursor':None}
@app.get(API+'/sessions/{sid}/sources/{src}/content')
def content(sid:str,src:str,oid=Depends(owner)):
    with tx() as c:
        own_session(c,sid,oid);s=one(c,select(sources).where(sources.c.id==src,sources.c.session_id==sid,sources.c.status=='READY'))
        if not s:fail(404,'Not found')
        return {'chunks':read(s)['chunks']}
@app.delete(API+'/sessions/{sid}/sources/{src}',status_code=204)
def remove_source(sid:str,src:str,oid=Depends(owner)):
    with tx() as c:
        own_session(c,sid,oid,True)
        if active(c,sid):fail(409,'Active source revocation requires R3')
        res=c.execute(update(sources).where(sources.c.id==src,sources.c.session_id==sid,sources.c.status!='REVOKED').values(status='REVOKED',raw=None,data=dumps({'chunks':[],'error':None})))
        if not res.rowcount:fail(404,'Not found')
@app.post(API+'/sessions/{sid}/runs',status_code=202)
def start(sid:str,data:StartRunRequest,oid=Depends(owner)):
    with tx() as c:
        # Owner row lock serializes admission across different sessions.
        one(c,select(users).where(users.c.id==oid).with_for_update());s=own_session(c,sid,oid,True);h=digest(data.model_dump());old=one(c,select(runs).where(runs.c.session_id==sid,runs.c.idem==data.idempotency_key))
        if old:
            if old['request_hash']!=h:fail(409,'Idempotency conflict')
            return run_view(own_run(c,old['id'],oid))
        if s['version']!=data.expected_session_version:fail(409,'Session version conflict')
        if c.scalar(select(func.count()).select_from(runs.join(sessions)).where(sessions.c.owner==oid,runs.c.state.in_(['QUEUED','RUNNING','WAITING_INPUT']))):fail(429,'One active run per owner')
        ss=c.execute(select(sources).where(sources.c.session_id==sid,sources.c.status!='REVOKED')).mappings().all()
        if any(x['status']!='READY' for x in ss):fail(409,'Source not READY')
        rid=uid();snap=uid();cfg=read(s)['config'];d={'snapshot_id':snap,'config':cfg,'sources':[x['id'] for x in ss],'calls':0};d['input_sha256']=digest(d)
        c.execute(insert(runs).values(id=rid,session_id=sid,idem=data.idempotency_key,request_hash=h,state='QUEUED',version=1,seq=0,cursor='independent_prepare',epoch=0,lease_until=0,data=dumps(d)));event(c,rid,'run.created',{'snapshot_id':snap});event(c,rid,'run.state_changed',{'from':None,'to':'QUEUED','reason':'admission'});return run_view(lock_run(c,rid))
@app.get(API+'/runs/{rid}')
def get_run(rid:str,oid=Depends(owner)):
    with tx() as c:return run_view(own_run(c,rid,oid))
@app.get(API+'/runs/{rid}/messages')
def messages(rid:str,oid=Depends(owner)):
    with tx() as c:
        r=own_run(c,rid,oid);rows=c.execute(select(artifacts).where(artifacts.c.run_id==rid,artifacts.c.published==1).order_by(artifacts.c.role)).mappings().all();return {'items':[{'message_id':x['id'],'role':x['role'],'opinion':read(x)['opinion']} for x in rows],'as_of_seq':r['seq'],'next_cursor':None}
@app.get(API+'/runs/{rid}/report')
def report(rid:str,oid=Depends(owner)):
    with tx() as c:
        own_run(c,rid,oid);r=one(c,select(reports).where(reports.c.run_id==rid));return read(r) if r else JSONResponse({'status':'PENDING'},202)
@app.get(API+'/runs/{rid}/report.md')
def report_md(rid:str,oid=Depends(owner)):
    p=report(rid,oid)
    if not isinstance(p,dict):return p
    return PlainTextResponse('# PolyMind R1 FIXTURE\n\n'+p['topic']+'\n\n'+p['recommendation']['rationale']+'\n\n'+'\n'.join('- '+x for x in p['minority_views']+p['limitations']),media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="polymind-fixture.md"'})
@app.get('/r1',response_class=HTMLResponse)
def ui():return Path(__file__).resolve().parents[2].joinpath('apps/web/r1.html').read_text(encoding='utf-8')
