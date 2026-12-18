import importlib.util
import sys
from pathlib import Path
from common import load,save

def run(history,out):
    history=Path(history);sys.path.insert(0,str(history))
    import e02
    from evaluate_e02 import parse_stream
    from e03 import generate_relation_chains,rank_chain_candidates
    results=[];prefix_cost=0;incremental_cost=0
    for split in ('dev','heldout'):
        predictions={(r['prediction']['episode_id'],r['prediction']['query_id']):r['prediction'] for r in e02.read_jsonl(history/f'results/e02/{split}.jsonl') if r.get('type')=='prediction' and r['prediction']['arm']=='S2'}
        for ep in parse_stream(e02.read_jsonl(history/f'inputs/e02/{split}.jsonl')):
            for q in ep['queries']:
                s=e02.initial_state(ep['facts']);cost=0
                for ev in ep['events']:
                    if ev['available_at']<=q['tick']:
                        s,entry=e02.apply_feedback(s,ev);cost+=entry['cost_ops']
                result=e02.select_output(s,q);old=predictions[(ep['episode_id'],q['query_id'])]
                results.append({'query':q['query_id'],'output_equal':result['active_relation_ids']==old['active_relation_ids'],'hash_equal':result['state_hash']==old['state_hash'],'prefix_update_cost':cost})
                prefix_cost+=cost
                if q['query_id'] in ('d-cold-q1','h-sterile-q1'):
                    reverse=e02.initial_state(ep['facts'])
                    for ev in reversed([e for e in ep['events'] if e['available_at']<=q['tick']]):reverse,_=e02.apply_feedback(reverse,ev)
                    results[-1]['reversed_output']=e02.select_output(reverse,q)['active_relation_ids'];results[-1]['original_output']=result['active_relation_ids']
        incremental_cost+=sum(r['cost_ops'] for r in e02.read_jsonl(history/f'results/e02/{split}-ledger.jsonl'))
    graph=load(history/'inputs/e03/graph.json');orders=[]
    import random
    edge_orders=[graph['edges'],list(reversed(graph['edges']))]
    for seed in range(5):
        shuffled=list(graph['edges']);random.Random(seed).shuffle(shuffled);edge_orders.append(shuffled)
    for edges in edge_orders:
        candidates,work=generate_relation_chains(edges,24,32,16)
        ranked=rank_chain_candidates(candidates,graph['initial_rules'])
        full,_=generate_relation_chains(edges)
        orders.append({'top2':[c['candidate_id'] for c in ranked[:2]],'candidates':[c['candidate_id'] for c in candidates],'work':work,'coverage':len(candidates)/len(full) if full else None})
    save(out,{'history_commit':'6d4f370ef3c484fb1947c372ccd103410ddb54b1','prefix_comparisons':results,'all_21_equal':all(r['hash_equal'] and r['output_equal'] for r in results),'prefix_update_ops':prefix_cost,'incremental_update_ops':incremental_cost,'old_C_orders':orders,'old_future_validation':'UNVERIFIED','old_issue_ids':{f'W501-{n:02}':'preserved; see W50.1 register; no product promotion' for n in range(1,12)}})

if __name__=='__main__':run(sys.argv[1],sys.argv[2])
