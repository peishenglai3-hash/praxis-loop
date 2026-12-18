"""Post-run audit only. Does not tune, regenerate, or alter frozen predictions."""
import json
from collections import defaultdict
from pathlib import Path
from common import load,save,canon
from experiment import read_gz
from evaluate import validate,loss,paired
from policy import predict,action

def review(root):
    root=Path(root)
    pub=load(root/'inputs/heldout.json');secret={w['episode']:w for w in load(root/'sealed/heldout.json')}
    worlds=[{**w,**secret[w['episode']]} for w in pub];wm={w['episode']:w for w in worlds}
    metrics=load(root/'results/heldout-metrics.json');base=load(root/'selection.json')['baseline']
    get=lambda arm:next(m for m in metrics['summary'] if m['arm']==arm and m['budget']==2048)
    a,b,minus=get('A'),get(base),get('A-')
    family_safe=all(a['family_loss'][f]-b['family_loss'][f]<=.05 for f in ('N','G','M'))
    structure=a['macro_loss']<b['macro_loss'] and a['macro_loss']<minus['macro_loss'] and sum(a['family_loss'][f]-b['family_loss'][f] for f in ('X','Z'))<0 and family_safe
    active=read_gz(root/'results/heldout-active.jsonl.gz');aws=[w for w in worlds if w['family']!='M']
    for strategy in ('T0','T1','B','C','MATCHED'):
        validate([r for r in active if r['strategy']==strategy],aws,['A'],[2048])
    global_losses=defaultdict(list);probes=defaultdict(list);horizons=[]
    for strategy in ('T0','T1','B','C','MATCHED'):
        for w in aws:
            rs=[r for r in active if r['strategy']==strategy and r['episode']==w['episode']];costs=[]
            for i,r in enumerate(rs):
                s=json.loads(r['state'])
                for x,z in ((0,0),(0,1),(1,0),(1,1)):
                    y=w['probe_table'].get(f"{r['tick']}:{x}:{z}")
                    if y is not None:costs.append(loss(action(predict(s,{'x':x,'z':z},'A')),y))
                if r['probe']['condition'] is not None:
                    horizons.append({'strategy':strategy,'episode':w['episode'],'tick':r['tick'],'condition':r['probe']['condition'],'arrives_at':r['tick']+1,'four_point_loss':sum(loss(v['action'],w['truth'][v['tick']-1]) for v in rs[i+1:i+5]),'points':len(rs[i+1:i+5])})
            if costs:global_losses[strategy].append({'episode':w['episode'],'family':w['family'],'schedule':w['schedule'],'loss':sum(costs)/len(costs)})
            selected=[r['probe']['condition'] for r in rs if r['probe']['condition'] is not None]
            probes[strategy].append({'episode':w['episode'],'selected':selected,'uncovered':[c for c in w['allowed'] if c not in selected]})
    global_macro={}
    for strategy,rs in global_losses.items():
        byfamily={f:sum(r['loss'] for r in rs if r['family']==f)/sum(r['family']==f for r in rs) for f in ('N','G','X','Z')}
        global_macro[strategy]={'family_loss':byfamily,'macro':sum(byfamily.values())/4,'I_excluded_reason':'no distinguishable check available; no hidden audit table supplied'}
    am=load(root/'results/heldout-active-metrics.json')['summary'];net={m['strategy']:m['macro_loss'] for m in am}
    evidence_h3=all(net['C']<net[s] for s in ('T0','T1','MATCHED')) and global_macro['C']['macro']<=global_macro['T0']['macro']
    report={'main_pair':paired(metrics,base),'H2_gate':{'loss_decrease':a['macro_loss']<b['macro_loss'],'better_than_A_minus':a['macro_loss']<minus['macro_loss'],'N_G_M_within_005':family_safe,'structural_benefit':structure,'coverage_difference':a['coverage']-b['coverage']},'active_net_loss':net,'active_full_domain':global_macro,'H3_outcome_gate':evidence_h3,'H3_budget_gate':'PARTIAL: scheduler counters/trigger keys/pending probes are held by harness and not included in per-policy byte fields; do not make same-total-memory efficacy claim','probe_coverage':probes,'probe_horizons':horizons,'R05':'NO_ACTION','D1':'NOT_RUN','author_independence':False,'engineering_gaps':['R02 U is a single-scope unbounded reference; no general cross-scope lifecycle integration','finite dedup tombstones can expire; delayed replay after expiry is not solved','classification-specific false split/merge counts not independently adjudicated because temporal and attribute explanations can remain compatible','full scheduler resident-byte enforcement and worker RSS instrumentation not implemented','L1/L2 are dev diagnostics only; no heldout diagnostic reruns','old C future relation truth remains UNVERIFIED']}
    report['engineering_gaps'][0]='R02 scoped lifecycle and typed text transitions subsequently added as developer regression only; independent heldout efficacy remains untested'
    report['R02_post_freeze_regression']='r02_lifecycle.py; does not change main frozen predictions'
    save(root/'results/output-review.json',report)
    print(canon({'H2':report['H2_gate'],'H3_outcome_gate':evidence_h3,'active_net':net,'active_global':global_macro}))

if __name__=='__main__':review(Path(__file__).parent)
