import argparse
import hashlib
import json
import platform
import shutil
import statistics
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path
from common import canon,digest,load,save
from world import generate,public_fingerprint
from experiment import run_matrix,active_trial,read_gz
from evaluate import paired
from provenance import trial
from supplements import run as supplements

ROOT=Path(__file__).parent
CODE=['common.py','world.py','policy.py','evaluate.py','experiment.py','provenance.py','audit.py','run.py','supplements.py','tests/test_contract.py']

def store_worlds(root,split,worlds):
    public=[{k:v for k,v in w.items() if k not in ('truth','probe_table','family','mechanism','schedule')} for w in worlds]
    sealed=[{k:w[k] for k in ('episode','truth','probe_table','family','mechanism','schedule')} for w in worlds]
    save(root/f'inputs/{split}.json',public);save(root/f'sealed/{split}.json',sealed)

def get_worlds(root,split):
    private={w['episode']:w for w in load(root/f'sealed/{split}.json')}
    return [{**w,**private[w['episode']]} for w in load(root/f'inputs/{split}.json')]

def hashes(root,paths):return {p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths}

def checked(root):
    manifest=load(root/'freeze.json')
    if hashes(root,list(manifest['hashes']))!=manifest['hashes']:raise ValueError('frozen code/input changed')
    return manifest

def main():
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['audit','dev','freeze','heldout','verify','reproduce']);ap.add_argument('--out',default='clean-replay');args=ap.parse_args()
    if args.command=='audit':
        h=ROOT.parents[1]/'history/research/w2026-50.1'
        subprocess.run([sys.executable,'-B',str(ROOT/'audit.py'),str(h),str(ROOT/'results/history-audit.json')],check=True)
        print('historical audit saved');return
    if args.command=='dev':
        if (ROOT/'freeze.json').exists():raise ValueError('dev disabled after freeze')
        worlds=generate('dev');store_worlds(ROOT,'dev',worlds)
        save(ROOT/'results/provenance.json',trial())
        metrics,_=run_matrix(worlds,ROOT,'dev')
        choices=[m for m in metrics['summary'] if m['arm'] in ('P','K','C') and m['budget']==2048]
        best=min(choices,key=lambda m:(m['macro_loss'],['P','K','C'].index(m['arm'])))
        save(ROOT/'selection.json',{'baseline':best['arm'],'macro_loss':best['macro_loss'],'candidates':choices,'parameters':{'window':8,'split_gain':0.05,'merge_batches':2},'holdout_seed_commitment':digest([83003,90922,98841,106760]),'exclusions':[]})
        # L1/L2 diagnostics are separate tables and datasets, not added to primary sample size.
        for level in ('L1','L2'):
            ds=generate('dev',level);store_worlds(ROOT,f'dev-{level}',ds);run_matrix(ds,ROOT,f'dev-{level}',True)
        active_trial(worlds,ROOT,'dev');supplements(worlds,ROOT,'dev');print(canon(load(ROOT/'selection.json')));return
    if args.command=='freeze':
        if (ROOT/'freeze.json').exists():raise ValueError('freeze exists; no overwrite')
        subprocess.run([sys.executable,'-B',str(ROOT/'evaluate.py'),'--split','dev'],check=True)
        paths=CODE+['selection.json','inputs/dev.json','inputs/dev-L1.json','inputs/dev-L2.json','sealed/dev.json','sealed/dev-L1.json','sealed/dev-L2.json','results/dev-metrics.json']
        save(ROOT/'freeze.json',{'schema':'PX-W502-PLAN-001','python':platform.python_version(),'platform':platform.platform(),'hashes':hashes(ROOT,paths),'baseline':load(ROOT/'selection.json')['baseline'],'heldout_not_generated':True})
        print('dev selection frozen');return
    if args.command=='heldout':
        checked(ROOT)
        if (ROOT/'inputs/heldout.json').exists():raise ValueError('heldout already generated; use verify/reproduce')
        worlds=generate('heldout');store_worlds(ROOT,'heldout',worlds)
        save(ROOT/'heldout-lock.json',{'hashes':hashes(ROOT,['inputs/heldout.json','sealed/heldout.json']),'generated_after_freeze':True,'freeze_sha256':hashlib.sha256((ROOT/'freeze.json').read_bytes()).hexdigest()})
        metrics,_=run_matrix(worlds,ROOT,'heldout');active_trial(worlds,ROOT,'heldout');supplements(worlds,ROOT,'heldout')
        save(ROOT/'results/paired.json',[paired(metrics,a) for a in ('K','P','C','A-')]);print(canon([m for m in metrics['summary'] if m['budget']==2048]));return
    if args.command=='verify':
        checked(ROOT);lock=load(ROOT/'heldout-lock.json')
        if hashes(ROOT,['inputs/heldout.json','sealed/heldout.json'])!=lock['hashes']:raise ValueError('heldout input changed')
        from evaluate import validate,summarize
        for split in ('dev','heldout'):
            worlds=get_worlds(ROOT,split);rs=read_gz(ROOT/f'results/{split}-predictions.jsonl.gz')
            validate(rs,worlds,('F','K','P','C','A','A-'),(1024,2048,4096))
            if summarize(rs,worlds)!=load(ROOT/f'results/{split}-metrics.json'):raise ValueError('scoring replay mismatch')
            subprocess.run([sys.executable,'-B',str(ROOT/'evaluate.py'),'--split',split],check=True)
        dev=get_worlds(ROOT,'dev');ho=get_worlds(ROOT,'heldout')
        fs=[public_fingerprint(w) for w in dev]; hs=[public_fingerprint(w) for w in ho]
        save(ROOT/'results/fingerprints.json',{'dev':fs,'heldout':hs,'dev_unique':len(set(fs)),'heldout_unique':len(set(hs)),'cross_split_duplicates':sorted(set(fs)&set(hs)),'I_twins_intentionally_share_visible_stream':True})
        print('freeze/input/rows/scoring verified');return
    if args.command=='reproduce':
        checked(ROOT);target=Path(args.out).resolve()
        if target.exists():raise ValueError('replay target exists')
        target.mkdir(parents=True)
        worlds=get_worlds(ROOT,'heldout');runs=[];times=[];peaks=[]
        for rep in range(3):
            start=time.perf_counter();tracemalloc.start()
            dest=target/str(rep);metrics,rs=run_matrix(worlds,dest,'heldout');active_trial(worlds,dest,'heldout')
            _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
            times.append(time.perf_counter()-start);peaks.append(peak)
            original=read_gz(ROOT/'results/heldout-predictions.jsonl.gz')
            runs.append({'prediction_hash':digest(rs),'original_hash':digest(original),'equal':rs==original,'metrics_equal':metrics==load(ROOT/'results/heldout-metrics.json')})
        if not all(r['equal'] and r['metrics_equal'] for r in runs):raise ValueError('clean replay divergence')
        save(ROOT/'results/reproduction.json',{'runs':runs,'wall_seconds':times,'median_seconds':statistics.median(times),'range_seconds':[min(times),max(times)],'harness_python_allocation_peaks':peaks,'worker_allocation_not_measured':True})
        print(canon(load(ROOT/'results/reproduction.json')))

if __name__=='__main__':main()
