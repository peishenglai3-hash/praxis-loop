"""Pure byte-state policy; stdin receives visible records only. No data-file access."""
import json
import sys
from common import canon,digest

def probability(records,mode,q,exclude=None):
    pool=[r for r in records if r[0]!=exclude]
    subset=pool
    if mode in ('x','z','xz'):
        subset=[r for r in pool if (mode=='x' and r[2]==q['x']) or (mode=='z' and r[3]==q['z']) or (mode=='xz' and r[2:4]==[q['x'],q['z']])]
        if len(subset)<2:subset=pool
    return (sum(r[4] for r in subset)+1)/(len(subset)+2)

def loo(records,mode):
    if not records:return 0.25
    if mode in ('x','z'):
        pos=2 if mode=='x' else 3
        if any(sum(r[pos]==v for r in records)<2 for v in (0,1)):return 1.0
    return sum((probability(records,mode,{'x':r[2],'z':r[3]},r[0])-r[4])**2 for r in records)/len(records)

def action(p):
    return None if min(p,1-p)>=0.25 else int(p>0.5)

def update(state,batch,tick,arm,budget,no_merge=False,locked_mode=None):
    s=json.loads(state) if state else {'r':[],'mode':'global','merge':0,'seen':[],'rev':0}
    before=canon(s); new=[]; rejected=[]; ignored=[]
    # Canonical processing makes simultaneous rows independent of list order.
    for e in sorted(batch,key=lambda e:(e['observed_at'],e.get('root_id') or '',e['event_id'])):
        if e['available_at']>tick:raise ValueError('future event')
        root=e.get('root_id')
        if not root or len(root)>40 or len(e['event_id'])>40 or not e.get('source_id'):
            rejected.append(e['event_id']);continue
        if e['kind'] in ('summary','aggregate'):
            ignored.append(e['event_id']);continue
        if e['kind']=='retract':
            s['r']=[r for r in s['r'] if r[0]!=e.get('target_root')];continue
        if root in s['seen']:continue
        value=e.get('value')
        if value is None:value=e['attempt'] if e['success'] else 1-e['attempt']
        if value not in (0,1) or e['x'] not in (0,1) or e['z'] not in (0,1):raise ValueError('invalid feedback payload')
        s['r'].append([root,int(e['observed_at']),e['x'],e['z'],value])
        s['seen'].append(root);new.append(root)
    s['r'].sort(key=lambda r:(r[1],r[0]))
    reads=len(s['r']); evicted=[]
    # Independent dedup tombstones are retained in byte budget and bounded.
    if arm!='F':
        s['seen']=s['seen'][-32:]
        if arm!='K':
            evicted.extend(r[0] for r in s['r'][:-8]);s['r']=s['r'][-8:]
    old=s['mode']; scores={m:loo(s['r'],m) for m in ('global','x','z')}
    if new and arm in ('A','A-','F','K'):
        best=min(('x','z'),key=lambda m:(scores[m],m))
        if scores['global']-scores[best]>=0.05:
            s['mode']=best;s['merge']=0
        elif s['mode']!='global' and scores['global']-scores[s['mode']]<=0:
            s['merge']=min(2,s['merge']+1)
            if s['merge']>=2 and not no_merge:s['mode']='global';s['merge']=0
        else:s['merge']=0
    if locked_mode is not None:s['mode']=locked_mode
    if old!=s['mode']:s['rev']=min(65535,s['rev']+1)
    if arm!='F':
        while len(canon(s).encode())>budget and s['r']:
            evicted.append(s['r'].pop(0)[0])
        while len(canon(s).encode())>budget and s['seen']:s['seen'].pop(0)
        if len(canon(s).encode())>budget:raise ValueError('state budget exceeded')
    revision=None
    if old!=s['mode']:
        revision={'old':old,'new':s['mode'],'scores':scores,'support_roots':[r[0] for r in s['r']],'counter_roots':[r[0] for r in s['r'] if r[4]==0], 'next_discriminating_observation':'independent measurement where global/x/z predictions differ','withdrawal':'two independent batches with nonpositive LOO gain'}
    return s,{'reads':reads,'updates':len(new),'evicted':evicted,'rejected':rejected,'ignored':ignored,'revision':revision,'state_input_bytes':len(before.encode()),'old_mode':old,'scores':scores}

def predict(s,q,arm):
    mode='global' if arm in ('P','A-') else 'xz' if arm=='C' else s['mode']
    return probability(s['r'],mode,q)

def step(state,batch,query,arm,budget,no_merge=False,locked_mode=None):
    if arm=='K':
        prior=json.loads(state) if state else {}
        raw=prior.get('raw',[])+list(batch);dropped=[]
        while True:
            s,info=update('',raw,query['tick'],'F',budget,no_merge,locked_mode)
            s['raw']=raw
            if len(canon(s).encode())<=budget:break
            if not raw:raise ValueError('K empty state overflow')
            dropped.append(raw.pop(0)['root_id'])
        info['evicted']=dropped;info['k']=len(raw)
    else:
        s,info=update(state,batch,query['tick'],arm,budget,no_merge,locked_mode)
    p=predict(s,query,arm)
    return {'state':canon(s),'p':p,'action':action(p),'roots':[r[0] for r in s['r']],'info':info}

def schedule(state,tick,allowed,strategy,used,triggered):
    s=json.loads(state);conditions=sorted(allowed); rec=s['r']
    result={'condition':None,'reason':'NO_ACTION','key':None,'alternatives':[]}
    if used>=2 or not conditions:return result
    if strategy=='T1':
        if tick in (6,12):result.update(condition=conditions[used%len(conditions)],reason='fixed polling')
        return result
    key=digest(sorted(r[0] for r in rec))
    if key in triggered:return result
    values=[]
    for x,z in conditions:
        q={'x':x,'z':z};ps={m:probability(rec,m,q) for m in ('global','x','z')}
        values.append({'condition':[x,z],'predictions':ps,'gap':max(ps.values())-min(ps.values())})
    result['alternatives']=values
    if strategy=='B':
        for x,z in conditions:
            rs=[r for r in rec if r[2:4]==[x,z]]
            if {r[4] for r in rs}=={0,1}:
                result.update(condition=[x,z],reason='independent opposing roots',key=key);break
    elif strategy=='C' and values:
        best=max(values,key=lambda v:(v['gap'],-v['condition'][0],-v['condition'][1]))
        if best['gap']>=0.25:result.update(condition=best['condition'],reason='explanation disagreement',key=key)
    return result

def main():
    for line in sys.stdin:
        try:
            request=json.loads(line)
            if request.get('op')=='replay':
                scratch='';args=request['args']
                for tick,batch in args['history']:
                    out=step(scratch,batch,{'tick':tick,'x':args['query']['x'],'z':args['query']['z']},'F',args['budget']);scratch=out['state']
            elif request.get('op')=='schedule':out=schedule(**request['args'])
            else:out=step(**request['args'])
            print(canon({'ok':True,'result':out}),flush=True)
        except Exception as exc:print(canon({'ok':False,'error':str(exc)}),flush=True)

if __name__=='__main__':main()
