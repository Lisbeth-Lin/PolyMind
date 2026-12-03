"""DB-authoritative R1 candidate. SQLite is a preview/test profile, never a PG gate."""
import os, json, hashlib, time
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4, uuid5, UUID
from sqlalchemy import create_engine, MetaData, Table, Column, String, Integer, Text, LargeBinary, Float, ForeignKey, UniqueConstraint, select, update, insert, delete, func, text

M=MetaData()
def table(name,*cols): return Table(name,M,*cols)
def pk(): return Column('id',String(36),primary_key=True)
def js(): return Column('data',Text,nullable=False)
users=table('r1_users',pk(),Column('email',String(254),unique=True,nullable=False),Column('password',Text,nullable=False))
logins=table('r1_logins',Column('token_hash',String(64),primary_key=True),Column('owner',ForeignKey(users.c.id),nullable=False),Column('expires',Float,nullable=False))
sessions=table('r1_sessions',pk(),Column('owner',ForeignKey(users.c.id),nullable=False,index=True),Column('version',Integer,nullable=False),Column('deleted',Integer,nullable=False,default=0),js())
sources=table('r1_sources',pk(),Column('session_id',ForeignKey(sessions.c.id),nullable=False,index=True),Column('sha',String(64),nullable=False),Column('status',String(30),nullable=False),Column('filename',String(255),nullable=False),Column('raw',LargeBinary),js(),UniqueConstraint('session_id','sha'))
runs=table('r1_runs',pk(),Column('session_id',ForeignKey(sessions.c.id),nullable=False,index=True),Column('idem',String(36),nullable=False),Column('request_hash',String(64),nullable=False),Column('state',String(30),nullable=False,index=True),Column('version',Integer,nullable=False),Column('seq',Integer,nullable=False),Column('cursor',String(40),nullable=False),Column('epoch',Integer,nullable=False),Column('lease_owner',String(36)),Column('lease_until',Float,nullable=False),js(),UniqueConstraint('session_id','idem'))
artifacts=table('r1_artifacts',pk(),Column('run_id',ForeignKey(runs.c.id),nullable=False),Column('role',String(20),nullable=False),Column('published',Integer,nullable=False),js(),UniqueConstraint('run_id','role'))
events=table('r1_events',Column('run_id',ForeignKey(runs.c.id),primary_key=True),Column('seq',Integer,primary_key=True),js())
journal=table('r1_journal',Column('id',String(36),primary_key=True),Column('run_id',ForeignKey(runs.c.id),nullable=False),js())
checkpoints=table('r1_checkpoints',Column('run_id',ForeignKey(runs.c.id),primary_key=True),Column('epoch',Integer,nullable=False),js())
reports=table('r1_reports',Column('run_id',ForeignKey(runs.c.id),primary_key=True),js())
URL=os.getenv('DATABASE_URL','sqlite:///r1-preview.db')
engine=create_engine(URL,connect_args={'timeout':30,'check_same_thread':False} if URL.startswith('sqlite') else {},pool_pre_ping=True)
def dumps(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(dumps(x).encode()).hexdigest()
def uid():return str(uuid4())
def stable(r,k):return str(uuid5(UUID(r),k))
def utc():return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def read(row):return json.loads(row['data'])
@contextmanager
def tx():
    with engine.connect() as c:
        try:
            if c.dialect.name=='sqlite': c.exec_driver_sql('BEGIN IMMEDIATE')
            else: c.begin()
            yield c
            c.commit()
        except BaseException:
            c.rollback();raise

def one(c,q):return c.execute(q).mappings().first()
def dbtime(c):
    if c.dialect.name=='postgresql':return float(c.scalar(text('SELECT EXTRACT(EPOCH FROM clock_timestamp())')))
    return time.time()
def lock_run(c,rid):return one(c,select(runs).where(runs.c.id==rid).with_for_update())
class StaleLease(RuntimeError):pass
def fence(c,rid,epoch,owner):
    r=lock_run(c,rid)
    if not r or r['epoch']!=epoch or r['lease_owner']!=owner or r['lease_until']<=dbtime(c) or r['state']!='RUNNING':raise StaleLease('invalid lease')
    s=one(c,select(sessions).where(sessions.c.id==r['session_id']))
    if s['deleted']:raise StaleLease('session deleted')
    return r

def event(c,rid,kind,payload):
    r=lock_run(c,rid);seq=r['seq']+1
    e={'event_id':uid(),'run_id':rid,'seq':seq,'type':kind,'schema_version':'1.0.0','timestamp':utc(),'trace_id':None,'run_version':r['version'],'payload':payload}
    c.execute(update(runs).where(runs.c.id==rid).values(seq=seq));c.execute(insert(events).values(run_id=rid,seq=seq,data=dumps(e)));return seq

def transition(c,rid,old,new,reason):
    allowed={('QUEUED','RUNNING'),('RUNNING','COMPLETED'),('RUNNING','FAILED_FINAL'),('RUNNING','STOPPED'),('RUNNING','STOP_REQUESTED'),('STOP_REQUESTED','STOPPED'),('QUEUED','CANCELLED'),('RUNNING','WAITING_INPUT'),('WAITING_INPUT','QUEUED')}
    if (old,new) not in allowed:raise ValueError('illegal R1 transition')
    r=lock_run(c,rid)
    if r['state']!=old:raise ValueError('state conflict')
    c.execute(update(runs).where(runs.c.id==rid).values(state=new,version=r['version']+1));event(c,rid,'run.state_changed',{'from':old,'to':new,'reason':reason})

def claim(worker):
    with tx() as c:
        t=dbtime(c);r=one(c,select(runs).join(sessions).where(sessions.c.deleted==0,runs.c.state.in_(['QUEUED','RUNNING']),runs.c.lease_until<=t).order_by(runs.c.id).with_for_update(skip_locked=True).limit(1))
        if not r:return None
        e=r['epoch']+1;c.execute(update(runs).where(runs.c.id==r['id']).values(epoch=e,lease_owner=worker,lease_until=t+30))
        if r['state']=='QUEUED':transition(c,r['id'],'QUEUED','RUNNING','worker_claim')
        return r['id'],e

def save_checkpoint(rid,epoch,worker,state):
    # Business checkpoint SPIKE, not LangGraph PostgresSaver. Fence and write share transaction.
    with tx() as c:
        fence(c,rid,epoch,worker)
        c.execute(delete(checkpoints).where(checkpoints.c.run_id==rid));c.execute(insert(checkpoints).values(run_id=rid,epoch=epoch,data=dumps(state)))

def initialize():M.create_all(engine)
