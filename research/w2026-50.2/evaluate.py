"""Independent output checks and scoring. Never imported by predictor."""
import math
from collections import defaultdict
from common import digest,canon

def loss(action,y,defer=0.25):
    return defer if action is None else int(action!=y)

def validate(records,worlds,arms,budgets):
    expected={(w['episode'],t['tick'],a,b) for w in worlds for t in w['queries'] for a in arms for b in budgets}
    seen=set(); roots={w['episode']:{e['root_id'] for e in w['events'] if e.get('root_id')} for w in worlds}
    for r in records:
        key=(r['episode'],r['tick'],r['arm'],r['budget'])
        if key not in expected or key in seen:raise ValueError('extra/duplicate prediction')
        seen.add(key)
        p=r['p']
        if not isinstance(p,(float,int)) or not math.isfinite(p) or not 0<=p<=1:raise ValueError('invalid probability')
        if r['action']!=(None if min(p,1-p)>=0.25 else int(p>0.5)):raise ValueError('action mismatch')
        if r['arm']!='F' and r['bytes']>r['budget']:raise ValueError('state capacity overflow')
        if r['bytes']!=len(r['state'].encode()) or digest(__import__('json').loads(r['state']))!=r['state_after']:raise ValueError('state hash mismatch')
        world=next(w for w in worlds if w['episode']==r['episode'])
        visible_roots={e['root_id'] for e in world['events'] if e.get('root_id') and e['available_at']<=r['tick']}
        if not set(r['roots'])<=visible_roots|set(r.get('probe_roots',[])):raise ValueError('invented or future source')
    if seen!=expected:raise ValueError('missing predictions')

def summarize(records,worlds,probe_cost=0.1,defer=0.25):
    wm={w['episode']:w for w in worlds};groups=defaultdict(list)
    for r in records:groups[(r['arm'],r['budget'],r.get('strategy','T0'),r['episode'])].append(r)
    per=[]
    for (arm,budget,strategy,eid),rs in groups.items():
        w=wm[eid];rs=sorted(rs,key=lambda r:r['tick']); n=len(rs)
        costs=[loss(r['action'],w['truth'][r['tick']-1],defer) for r in rs]
        probes=sum(r.get('probe',{}).get('condition') is not None for r in rs)
        acted=[r for r in rs if r['action'] is not None]
        wrong=[r for r in acted if r['action']!=w['truth'][r['tick']-1]]
        per.append({'arm':arm,'budget':budget,'strategy':strategy,'episode':eid,'family':w['family'],'schedule':w['schedule'],'n':n,'loss':(sum(costs)+probes*probe_cost)/n,'brier':sum((r['p']-w['truth'][r['tick']-1])**2 for r in rs)/n,'coverage':len(acted)/n,'action_error':len(wrong)/len(acted) if acted else None,'high_confident_errors':sum(max(r['p'],1-r['p'])>=0.8 for r in wrong),'probes':probes,'peak_bytes':max(r['bytes'] for r in rs),'evictions':sum(len(r['cost']['evicted']) for r in rs),'revisions':sum(r['revision'] is not None for r in rs),'always_defer':defer,'always_zero':sum(w['truth'])/n})
    # I twins count as a single schedule before equal-family aggregation.
    buckets=defaultdict(list)
    for p in per:buckets[(p['arm'],p['budget'],p['strategy'],p['family'],p['schedule'])].append(p)
    schedules=[]
    for key,ps in buckets.items():
        arm,budget,strategy,family,sched=key
        schedules.append(dict(arm=arm,budget=budget,strategy=strategy,family=family,schedule=sched,loss=sum(p['loss'] for p in ps)/len(ps),coverage=sum(p['coverage'] for p in ps)/len(ps),brier=sum(p['brier'] for p in ps)/len(ps)))
    methods=defaultdict(list)
    for p in schedules:methods[(p['arm'],p['budget'],p['strategy'])].append(p)
    summary=[]
    for (arm,budget,strategy),ss in methods.items():
        families={f:sum(p['loss'] for p in ss if p['family']==f)/sum(p['family']==f for p in ss) for f in sorted({p['family'] for p in ss})}
        summary.append({'arm':arm,'budget':budget,'strategy':strategy,'macro_loss':sum(families.values())/len(families),'family_loss':families,'schedules':len(ss),'coverage':sum(p['coverage'] for p in ss)/len(ss),'brier':sum(p['brier'] for p in ss)/len(ss),'worst':max((p for p in per if p['arm']==arm and p['budget']==budget and p['strategy']==strategy),key=lambda p:p['loss'])})
    return {'summary':summary,'schedules':schedules,'episodes':per}

def paired(summary,baseline,budget=2048):
    ss=summary['schedules'];aa={(s['family'],s['schedule']):s for s in ss if s['arm']=='A' and s['budget']==budget and s['strategy']=='T0'}
    bb={(s['family'],s['schedule']):s for s in ss if s['arm']==baseline and s['budget']==budget and s['strategy']=='T0'}
    ds=[aa[k]['loss']-bb[k]['loss'] for k in aa]
    return {'baseline':baseline,'n':len(ds),'mean_difference':sum(ds)/len(ds),'wins':sum(d< -1e-12 for d in ds),'ties':sum(abs(d)<=1e-12 for d in ds),'losses':sum(d>1e-12 for d in ds),'differences':ds}

if __name__=='__main__':
    import argparse
    from pathlib import Path
    from common import load,save
    from experiment import read_gz
    parser=argparse.ArgumentParser();parser.add_argument('--split',required=True);args=parser.parse_args()
    root=Path(__file__).parent
    public=load(root/f'inputs/{args.split}.json');secrets={w['episode']:w for w in load(root/f'sealed/{args.split}.json')}
    worlds=[{**w,**secrets[w['episode']]} for w in public]
    records=read_gz(root/f'results/{args.split}-predictions.jsonl.gz')
    validate(records,worlds,('F','K','P','C','A','A-'),(1024,2048,4096))
    result=summarize(records,worlds)
    if result!=load(root/f'results/{args.split}-metrics.json'):raise ValueError('independent scoring-process mismatch')
    save(root/f'results/{args.split}-independent-evaluation.json',{'rows_checked':len(records),'metrics_match':True,'author_independence':False,'process_independence':True,'evaluator_source_sha':__import__('hashlib').sha256(Path(__file__).read_bytes()).hexdigest()})
    print(canon({'split':args.split,'rows':len(records),'independent_process_match':True}))
