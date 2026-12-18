import gzip
import json
import random
import subprocess
import sys
import time
from pathlib import Path
from common import canon,digest,load,save
from evaluate import validate,summarize

class Worker:
    def __init__(self):
        self.process=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('policy.py'))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8')
    def call(self,op,args):
        self.process.stdin.write(canon({'op':op,'args':args})+'\n');self.process.stdin.flush()
        out=json.loads(self.process.stdout.readline())
        if not out['ok']:raise ValueError(out['error'])
        return out['result']
    def close(self):
        self.process.stdin.close();self.process.wait(timeout=10);self.process.stdout.close()

def run_world(worker,w,arm,budget,strategy='T0',permissions=None,matched=None,no_merge=False):
    state='';out=[];pending=[];history=[];used=0;triggered=[];probe_roots=[];calls=0
    for q in w['queries']:
        t=q['tick']; batch=[e for e in w['events'] if e['available_at']==t]+[e for e in pending if e['available_at']==t]
        history.append((t,batch));before=state
        # Scheduler sees updated state and allowed conditions before current request.
        if strategy!='T0':
            warm=worker.call('step',dict(state=state,batch=batch,query={'tick':t,'x':0,'z':0},arm=arm,budget=budget));calls+=1
            proposal=worker.call('schedule',dict(state=warm['state'],tick=t,allowed=w['allowed'] if permissions is None else permissions,strategy=strategy if strategy!='MATCHED' else 'T0',used=used,triggered=triggered));calls+=1
            if strategy=='MATCHED' and matched and t in matched:
                allowed=w['allowed'] if permissions is None else permissions
                proposal={'condition':random.Random(917+t).choice(allowed) if allowed else None,'reason':'post-hoc matched position control','key':None,'alternatives':[]}
        else:proposal={'condition':None,'reason':'NO_ACTION','key':None,'alternatives':[]}
        if proposal['condition'] is not None and used<2:
            x,z=proposal['condition'];used+=1
            if proposal.get('key'):triggered.append(proposal['key'])
            rid=digest(['measurement',t,x,z])[:10];probe_roots.append(rid)
            value=w['probe_table'][f'{t}:{x}:{z}']
            pending.append({'event_id':rid,'root_id':rid,'parent_ids':[],'source_id':'independent-check','kind':'observe','observed_at':t,'available_at':t+1,'x':x,'z':z,'value':value})
        if arm=='F':
            result=worker.call('replay',dict(history=history,query=q,budget=budget));calls+=1
        else:
            result=worker.call('step',dict(state=state,batch=batch,query=q,arm=arm,budget=budget,no_merge=no_merge));calls+=1
        state=result['state']
        # Hidden all-condition audit is computed on copies after prediction, never returned.
        audit=[]
        if strategy!='T0':
            for x,z in ((0,0),(0,1),(1,0),(1,1)):
                hidden=worker.call('step',dict(state=state,batch=[],query={'tick':t,'x':x,'z':z},arm=arm,budget=budget));calls+=1
                audit.append({'x':x,'z':z,'p':hidden['p'],'action':hidden['action'],'y':w['probe_table'].get(f'{t}:{x}:{z}')})
        out.append({'run_id':digest([arm,budget,strategy])[:12],'episode':w['episode'],'tick':t,'arm':arm,'budget':budget,'strategy':strategy,'visible_hash':digest({'batch':batch,'query':q}),'state_before':digest(json.loads(before)) if before else digest(None),'state_after':digest(json.loads(state)),'state':state,'bytes':len(state.encode()),'p':result['p'],'action':result['action'],'roots':result['roots'],'revision':result['info']['revision'],'probe':proposal,'probe_roots':list(probe_roots),'cost':result['info'],'hidden_audit':audit})
    return out,calls

def write_gz(path,rs):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('wb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:
            for r in rs:z.write((canon(r)+'\n').encode())

def read_gz(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:return [json.loads(line) for line in f]

def run_matrix(worlds,root,split,diagnostic=False):
    worker=Worker();records=[];started=time.perf_counter();calls=0
    try:
        for budget in (1024,2048,4096) if not diagnostic else (2048,):
            for arm in ('F','K','P','C','A','A-'):
                print(f'{split} budget={budget} arm={arm}',flush=True)
                for w in worlds:
                    rs,n=run_world(worker,w,arm,budget);records.extend(rs);calls+=n
    finally:worker.close()
    validate(records,worlds,('F','K','P','C','A','A-'),(2048,) if diagnostic else (1024,2048,4096))
    metrics=summarize(records,worlds)
    write_gz(root/'results'/f'{split}-predictions.jsonl.gz',records)
    save(root/'results'/f'{split}-metrics.json',metrics)
    save(root/'results'/f'{split}-resource.json',{'wall_seconds':time.perf_counter()-started,'worker_calls':calls,'rows':len(records),'scope':'end-to-end process communication plus policy; logical counters separate; Python allocation peak measured in reproduce'})
    return metrics,records

def active_trial(worlds,root,split):
    worker=Worker();records=[]
    try:
        for w in worlds:
            if w['family']=='M':continue
            matches={}
            for strategy in ('T0','T1','B','C','MATCHED'):
                rs,_=run_world(worker,w,'A',2048,strategy,matched=matches)
                records.extend(rs)
                if strategy=='C':matches={r['tick']:True for r in rs if r['probe']['condition'] is not None}
    finally:worker.close()
    metrics=summarize(records,[w for w in worlds if w['family']!='M'])
    write_gz(root/'results'/f'{split}-active.jsonl.gz',records);save(root/'results'/f'{split}-active-metrics.json',metrics)
    return metrics
