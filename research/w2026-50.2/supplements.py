"""Frozen secondary comparisons; never change primary predictions."""
import copy
import json
from collections import defaultdict
from common import save,digest
from experiment import Worker,run_world,read_gz,write_gz
from evaluate import summarize,loss

def run(worlds,root,split):
    base=read_gz(root/'results'/f'{split}-predictions.jsonl.gz')
    worker=Worker();no_merge=[];revisions=[];i_pairs=[];identity=[];permission=[];recoveries=[]
    try:
        for w in worlds:
            rs=[r for r in base if r['episode']==w['episode'] and r['arm']=='A' and r['budget']==2048]
            for i,r in enumerate(rs):
                if not r['revision']:continue
                alt=r['state'];alt_obj=json.loads(alt);alt_obj['mode']=r['revision']['old'];alt=__import__('common').canon(alt_obj)
                actual=[];cf=[]
                for q in w['queries'][i+1:i+5]:
                    batch=[e for e in w['events'] if e['available_at']==q['tick']]
                    result=worker.call('step',dict(state=alt,batch=batch,query=q,arm='A',budget=2048,locked_mode=r['revision']['old']));alt=result['state']
                    cf.append(loss(result['action'],w['truth'][q['tick']-1]));actual.append(loss(rs[q['tick']-1]['action'],w['truth'][q['tick']-1]))
                revisions.append({'episode':w['episode'],'tick':r['tick'],'revision':r['revision'],'future_points':len(cf),'tail_truncated':len(cf)<4,'loss_actual':sum(actual),'loss_freeze_change':sum(cf)})
            # Recovery is second consecutive correct action on the affected condition.
            for change in (5,23+w['schedule']) if w['family']=='M' else (5,):
                consecutive=0;recovered=None
                for r in rs[change-1:]:
                    q=w['queries'][r['tick']-1]
                    if w['family'] in ('X','M') and q['x']!=0:continue
                    consecutive=consecutive+1 if r['action']==w['truth'][r['tick']-1] else 0
                    if consecutive==2:recovered=r['tick'];break
                recoveries.append({'episode':w['episode'],'change_tick':change,'recovered_tick':recovered,'censored':recovered is None,'remaining_duration':len(rs)-change+1 if recovered is None else None})
            if w['family']=='M':
                nm,_=run_world(worker,w,'A',2048,no_merge=True);no_merge.extend(nm)
            if w['family']=='I' and w['mechanism']=='G':
                twin=next(v for v in worlds if v['family']=='I' and v['schedule']==w['schedule'] and v['mechanism']=='X')
                other=[r for r in base if r['episode']==twin['episode'] and r['arm']=='A' and r['budget']==2048]
                i_pairs.append({'schedule':w['schedule'],'identical_predictions':[r['p'] for r in rs]==[r['p'] for r in other],'pair_denominator':1})
            if w['schedule']==0 and w['family'] in ('N','G','X','Z','I'):
                renamed=copy.deepcopy(w)
                for e in renamed['events']:e['source_id']='swapped-author'
                before,_=run_world(worker,w,'A',2048,'C');after,_=run_world(worker,renamed,'A',2048,'C')
                identity.append({'episode':w['episode'],'prediction_equal':[r['p'] for r in before]==[r['p'] for r in after],'probe_equal':[r['probe'] for r in before]==[r['probe'] for r in after]})
                restricted,_=run_world(worker,w,'A',2048,'C',permissions=w['allowed'][:1]);permission.extend(restricted)
    finally:worker.close()
    write_gz(root/'results'/f'{split}-no-merge.jsonl.gz',no_merge)
    save(root/'results'/f'{split}-supplements.json',{'counterfactuals':revisions,'recoveries':recoveries,'I_twins':i_pairs,'identity_swap':identity,'restricted_permission_metrics':summarize(permission,[w for w in worlds if w['schedule']==0 and w['family'] in ('N','G','X','Z','I')]),'M_no_merge':summarize(no_merge,[w for w in worlds if w['family']=='M'])})
    # Fixed-history action-cost sensitivity; these costs do not retrain or resample.
    sensitivity=[]
    for defer in (.10,.25,.40):
        s=summarize(base,worlds,defer=defer)
        sensitivity.append({'defer_cost':defer,'mode':'fixed-history rescoring; threshold unchanged','summary':s['summary']})
    active=read_gz(root/'results'/f'{split}-active.jsonl.gz')
    for cost in (.05,.10,.20):
        s=summarize(active,[w for w in worlds if w['family']!='M'],probe_cost=cost)
        sensitivity.append({'probe_cost':cost,'mode':'fixed-history rescoring','summary':s['summary']})
    save(root/'results'/f'{split}-sensitivity.json',sensitivity)
