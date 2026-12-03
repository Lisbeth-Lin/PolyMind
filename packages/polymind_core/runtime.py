"""R1 fixture adapter and DB-backed segments. No real model or internet calls."""
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import select,insert,update,delete
from packages.polymind_core.store import *
from packages.polymind_core.contracts import ROLES,InitialOpinion
from io import BytesIO
from pathlib import PurePath
import zipfile

EXPERTS=ROLES[:3]
FIXTURE_MODEL='polymind-r1-fixture'
def binding(owner,role):
    return dict(role=role,connection_id=stable(owner,'fake'),connection_version=1,model_id=FIXTURE_MODEL,temperature_milli=0,max_output_tokens=512,capability_hash=digest('r1-fixture'))
def config_allowed(cfg,owner):
    return (cfg['source_mode']=='uploads_only' and cfg['egress_policy']=='local_only' and cfg['decision_contract']['version']==1 and cfg['approved_connection_ids']==[stable(owner,'fake')] and all(x==binding(owner,x['role']) for x in cfg['model_bindings']))
def label(ids,roles=ROLES):
    return dict(origin_ids=ids,sensitivity='PRIVATE',allowed_roles=list(roles),allowed_receivers=['local:fixture'],visibility='OWNER_ONLY')
def usage(calls=0):
    return dict(input_tokens=0,output_tokens=0,other_tokens=0,cost_micros=None,estimated=True,unknown_cost_micros=None,unknown_tokens=0,calls=calls,tools=0,active_ms=0,elapsed_ms=0)

def parse_bytes(name,b):
    ext=PurePath(name).suffix.lower()
    if ext in ('.txt','.md'):
        lines=b.decode('utf-8-sig').splitlines(); chunks=[{'kind':'line','start':i+1,'end':i+1,'text':x} for i,x in enumerate(lines) if x.strip()]
    elif ext=='.pdf':
        import fitz
        if not b.startswith(b'%PDF-'):raise ValueError('not PDF')
        with fitz.open(stream=b,filetype='pdf') as doc:
            if doc.needs_pass or len(doc)>500:raise ValueError('unsupported PDF')
            chunks=[{'kind':'page','start':i+1,'end':i+1,'text':p.get_text()} for i,p in enumerate(doc)]
        if not any(x['text'].strip() for x in chunks):return 'FAILED_NEEDS_OCR',[]
    elif ext=='.docx':
        from docx import Document
        with zipfile.ZipFile(BytesIO(b)) as z:
            info=z.infolist()
            if len(info)>2000 or sum(x.file_size for x in info)>50*1024*1024 or 'word/document.xml' not in z.namelist():raise ValueError('unsafe DOCX')
        doc=Document(BytesIO(b));chunks=[{'kind':'paragraph','start':i+1,'end':i+1,'text':p.text} for i,p in enumerate(doc.paragraphs) if p.text.strip()]
    else:raise ValueError('unsupported file')
    chunks=[x for x in chunks if x['text'].strip()]
    if not chunks or len(chunks)>10000 or sum(len(x['text']) for x in chunks)>2_000_000:raise ValueError('empty or oversized extracted content')
    return 'READY',chunks

def parse_one():
    # R1 short parse jobs are serialized under a row lock, not a production parse sandbox.
    with tx() as c:
        s=one(c,select(sources).join(sessions).where(sources.c.status=='PENDING',sessions.c.deleted==0).with_for_update(skip_locked=True).limit(1))
        if not s:return False
        try:status,chunks=parse_bytes(s['filename'],s['raw']);error=None if status=='READY' else 'OCR_REQUIRED'
        except Exception:status,chunks,error='FAILED',[],'PARSE_FAILED'
        c.execute(update(sources).where(sources.c.id==s['id']).values(status=status,data=dumps({'chunks':chunks,'error':error})))
        return True

def initial_opinion(role,context):
    # Only the immutable task snapshot and authorized source IDs are passed. No peer data.
    messages={'proposer':'提出候选方向并识别待验证目标。','skeptic':'检查未经证实的假设及潜在反例。','pragmatist':'检查资源约束并提出最小验证步骤。'}
    return InitialOpinion.model_validate({'claims':[{'local_key':'c1','kind':'TO_VERIFY','text':messages[role],'evidence_ids':[]}],'assumptions':['这是确定性测试桩，未分析材料语义。'],'options':[],'risks':['真实证据尚未核验'],'actions':['等待 R2 真实议题与决策引擎'],'reasoning_summary':messages[role]+'（FIXTURE，不是真实分析）'}).model_dump()

def finish(c,r,reason=None):
    rid=r['id'];d=read(r);published=c.execute(select(artifacts).where(artifacts.c.run_id==rid,artifacts.c.published==1).order_by(artifacts.c.role)).mappings().all();partial=reason is not None
    rep=dict(report_id=stable(rid,'report'),run_id=rid,version=1,parent_report_id=None,plan_version=None,context_version=0,decision_contract=d['config']['decision_contract'],policy_version='1.0.0',topic=d['config']['topic'],task=d['config']['prompt'],options=[],assessments=[],recommendation=dict(status='insufficient',selected_option_ids=[],assessment_ids=[],intervals=[],rationale='R1 FIXTURE：未实现真实议题抽取、辩论与方案评估。',limitations=['不可用于真实决策'],validation_actions=['R2 实现审议与评估']),minority_views=[read(x)['opinion']['reasoning_summary'] for x in published],open_issue_ids=[],overflow=[],evidence_ids=[],limitations=['FIXTURE：仅验证执行链路，未调用真实模型；Token 不计为实测。'],actions=['R2 后再进行真实决策评价'],usage=usage(d.get('calls',0)),partial=partial,stop_reason=reason)
    c.execute(insert(reports).values(run_id=rid,data=dumps(rep)))
    c.execute(update(runs).where(runs.c.id==rid).values(cursor='done'))
    event(c,rid,'recommendation.created',{'report_id':rep['report_id'],'status':'insufficient'});event(c,rid,'report.created',{'report_id':rep['report_id'],'version':1,'partial':partial})
    if reason=='BUDGET':transition(c,rid,'RUNNING','STOP_REQUESTED','budget');transition(c,rid,'STOP_REQUESTED','STOPPED','partial_report')
    else:transition(c,rid,'RUNNING','FAILED_FINAL' if partial else 'COMPLETED','fixture_report')


def step(rid,epoch,worker,crash_after_commit=False):
    # R1 candidate: SQL-backed dispatch, not a LangGraph integration. R1a gate still open.
    with tx() as c:
        r=fence(c,rid,epoch,worker);d=read(r);cursor=r['cursor'];c.execute(update(runs).where(runs.c.id==rid).values(lease_until=dbtime(c)+30))
        if cursor=='independent_prepare':
            if d['config']['budget']['max_calls']<3:finish(c,r,'BUDGET');return
            for role in EXPERTS:event(c,rid,'agent.research.started',{'assignment_id':stable(rid,role),'role':role})
            c.execute(update(runs).where(runs.c.id==rid).values(cursor='independent_execute'))
            c.execute(insert(journal).values(id=stable(rid,cursor),run_id=rid,data=dumps({'status':'COMMITTED','cursor':cursor})))
            return
        if cursor=='independent_execute':
            snapshot={'snapshot_id':d['snapshot_id'],'config':d['config'],'source_ids':d['sources']}
        elif cursor=='release_barrier':
            rows=c.execute(select(artifacts).where(artifacts.c.run_id==rid).order_by(artifacts.c.role)).mappings().all()
            if len(rows)!=3:finish(c,r,'INSUFFICIENT_AGENTS');return
            ids=[]
            for x in rows:
                ids.append(x['id']);c.execute(update(artifacts).where(artifacts.c.id==x['id']).values(published=1));event(c,rid,'agent.opinion.published',{'assignment_id':stable(rid,x['role']),'opinion_id':x['id'],'role':x['role']})
            event(c,rid,'opinion.barrier_released',{'opinion_ids':ids,'missing_roles':[]});c.execute(update(runs).where(runs.c.id==rid).values(cursor='finalize',version=r['version']+1));c.execute(insert(journal).values(id=stable(rid,cursor),run_id=rid,data=dumps({'status':'COMMITTED','cursor':cursor})));return
        elif cursor=='finalize':finish(c,r);return
        else:raise RuntimeError('unknown cursor')
    # All three receive the same frozen snapshot without access to storage or peer results.
    with ThreadPoolExecutor(max_workers=3) as pool: results=list(pool.map(lambda role:initial_opinion(role,snapshot),EXPERTS))
    with tx() as c:
        r=fence(c,rid,epoch,worker);d=read(r)
        if r['cursor']!='independent_execute':return
        for role,opinion in zip(EXPERTS,results):
            aid=stable(rid,role);oid=stable(rid,'opinion:'+role)
            manifest=dict(manifest_id=stable(rid,'manifest:'+role),assignment_id=aid,snapshot_id=d['snapshot_id'],context_version=0,plan_version=None,role=role,policy_version='1.0.0',prompt_version='fixture-1',skill_versions=[],ordered_refs=d['sources'],label=label(d['sources'],[role]),token_estimate=0,input_digest=digest({'role':role,'snapshot':snapshot}))
            c.execute(insert(artifacts).values(id=oid,run_id=rid,role=role,published=0,data=dumps({'opinion':opinion,'manifest':manifest})));event(c,rid,'agent.research.finished',{'assignment_id':aid,'role':role,'outcome':'SUCCESS'})
        d['calls']=3;c.execute(update(runs).where(runs.c.id==rid).values(cursor='release_barrier',data=dumps(d)));c.execute(insert(journal).values(id=stable(rid,cursor),run_id=rid,data=dumps({'status':'COMMITTED','cursor':cursor})))
    if crash_after_commit:raise RuntimeError('injected crash after business commit')
    save_checkpoint(rid,epoch,worker,{'cursor':'release_barrier','snapshot_id':d['snapshot_id']})

def work_once(worker):
    if parse_one():return True
    job=claim(worker)
    if not job:return False
    rid,epoch=job
    while True:
        with tx() as c:
            r=lock_run(c,rid)
            if r['state']!='RUNNING':break
        step(rid,epoch,worker)
    return True
