import copy
import json
import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).parents[1]))
from common import canon,digest
from policy import step,update,action
from world import generate
from provenance import make,assess
from evaluate import loss,validate
from experiment import Worker,run_world

class Contracts(unittest.TestCase):
    def event(self,i=1,value=0):
        return dict(make(f'r{i}',value),x=0,z=0)
    def test_l1_l2_equivalence_and_aggregate_not_attributed(self):
        for y in (0,1):
            for attempted in (0,1):
                e=self.event();e.pop('value');e.update(attempt=attempted,success=int(y==attempted))
                r=step('',[e],{'tick':2,'x':0,'z':0},'A',2048)
                self.assertEqual(json.loads(r['state'])['r'][0][4],y)
        e=dict(self.event(),kind='aggregate',total_success=1)
        self.assertEqual(step('',[e],{'tick':2,'x':0,'z':0},'A',2048)['roots'],[])
    def test_future_and_bad_payload_rejected(self):
        with self.assertRaises(ValueError):step('',[dict(self.event(),available_at=8)],{'tick':2,'x':0,'z':0},'A',2048)
        with self.assertRaises(ValueError):step('',[dict(self.event(),value=5)],{'tick':2,'x':0,'z':0},'A',2048)
    def test_same_batch_order_and_identity_do_not_change_state(self):
        es=[self.event(1,0),self.event(2,1)]
        one=step('',es,{'tick':2,'x':0,'z':0},'A',2048)
        changed=[dict(e,source_id='different') for e in reversed(es)]
        self.assertEqual(one,step('',changed,{'tick':2,'x':0,'z':0},'A',2048))
    def test_no_empty_step_drift_and_state_restart(self):
        q={'tick':2,'x':0,'z':0};r=step('',[self.event()],q,'A',2048)
        s=step(r['state'],[],q,'A',2048)
        self.assertEqual(s['p'],r['p']);self.assertEqual(s['state'],r['state'])
        worker=Worker()
        try:self.assertEqual(s,worker.call('step',dict(state=r['state'],batch=[],query=q,arm='A',budget=2048)))
        finally:worker.close()
    def test_capacity_covers_seen_roots_and_k_records(self):
        es=[dict(self.event(i,i%2),observed_at=i,available_at=i) for i in range(1,40)]
        for arm in ('K','P','C','A','A-'):
            r=step('',es,{'tick':40,'x':0,'z':0},arm,1024)
            self.assertLessEqual(len(r['state'].encode()),1024)
    def test_provenance_copies_independent_roots_cycles_and_missing(self):
        es=[make('a',0),make('b',1)]
        base=assess(es,'D')
        relays=[make(f'c{i}',1,root='b',parents=['b'],kind='relay') for i in range(8)]
        self.assertEqual(assess(es+relays,'D')['p'],base['p'])
        self.assertGreater(assess(es+relays,'S2')['p'],base['p'])
        self.assertGreater(assess(es+[make('d',1)],'D')['p'],base['p'])
        bad=[make('x',1,root='x',parents=['y']),make('y',1,root='x',parents=['x']),make('missing',0,parents=['absent'])]
        self.assertEqual(len(assess(bad)['quarantined']),3)
    def test_conflict_permutation_retraction_summary(self):
        a,b=make('a',0),make('b',1)
        self.assertEqual(assess([a,b]),assess([b,a]))
        self.assertTrue(assess([a,b])['unresolved'])
        withdrawal=dict(make('w',0,3,kind='retract'),target_root='b')
        self.assertFalse(assess([a,b,withdrawal])['unresolved'])
        summary=make('s',1,root='b',parents=['b'],kind='summary')
        self.assertEqual(assess([a,b,summary]),assess([a,b]))
    def test_cost_handcalculation(self):
        self.assertAlmostEqual((loss(1,0)+loss(None,1)+loss(0,0)+loss(1,1)+0.1)/4,1.35/4)
    def test_no_eviction_incremental_equals_f_replay(self):
        worker=Worker();history=[];state='';q={'tick':1,'x':0,'z':0}
        try:
            for tick in range(1,8):
                e=dict(self.event(tick,tick%2),observed_at=tick,available_at=tick)
                q['tick']=tick;history.append((tick,[e]))
                inc=worker.call('step',dict(state=state,batch=[e],query=q,arm='F',budget=2048));state=inc['state']
                rep=worker.call('replay',dict(history=history,query=q,budget=2048))
                self.assertEqual(inc,rep)
        finally:worker.close()
    def test_delayed_copy_does_not_refresh_evidence_or_repeat_vote(self):
        original=make('r',1);copy=dict(make('c',1,root='r',parents=['r'],kind='relay'),available_at=9)
        self.assertEqual(assess([original,copy],'D')['independent_votes'],1)
        copy['observed_at']=9
        self.assertIn('c',assess([original,copy],'D')['quarantined'])
    def test_freeze_missing_and_tampered_fail_closed(self):
        import tempfile
        from run import checked,hashes
        from common import save
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(FileNotFoundError):checked(root)
            (root/'code.py').write_text('original')
            save(root/'freeze.json',{'hashes':hashes(root,['code.py'])})
            checked(root);(root/'code.py').write_text('tampered')
            with self.assertRaises(ValueError):checked(root)
    def test_i_twins_indistinguishable_and_no_cross_split_duplicate(self):
        from world import public_fingerprint
        dev=generate('dev');heldout=generate('heldout')
        for schedule in range(4):
            pair=[w for w in dev if w['family']=='I' and w['schedule']==schedule]
            self.assertEqual(public_fingerprint(pair[0]),public_fingerprint(pair[1]))
            self.assertNotEqual(pair[0]['truth'],pair[1]['truth'])
        self.assertFalse({public_fingerprint(w) for w in dev}&{public_fingerprint(w) for w in heldout})
    def test_gx_prefix_and_future_suffix_do_not_change_early_predictions(self):
        ds=generate('dev');g=next(w for w in ds if w['episode']=='G-0-G');x=next(w for w in ds if w['episode']=='X-0-X')
        worker=Worker()
        try:
            a,_=run_world(worker,g,'A',2048);b,_=run_world(worker,x,'A',2048)
            self.assertEqual([r['p'] for r in a[:6]],[r['p'] for r in b[:6]])
            modified=copy.deepcopy(g);modified['events']=[dict(e,value=1) if e['available_at']>12 else e for e in modified['events']]
            c,_=run_world(worker,modified,'A',2048)
            self.assertEqual([r['p'] for r in a[:12]],[r['p'] for r in c[:12]])
        finally:worker.close()
    def test_scorer_rejects_missing_duplicate_extra_probability_and_budget(self):
        w=generate('dev')[0];worker=Worker()
        try:rs,_=run_world(worker,w,'A',2048)
        finally:worker.close()
        validate(rs,[w],['A'],[2048])
        for bad in (rs[:-1],rs+[rs[0]],rs+[dict(rs[0],tick=999)]):
            with self.assertRaises(ValueError):validate(bad,[w],['A'],[2048])
        for mutation in ({'p':math.nan},{'p':1.1},{'bytes':2049},{'roots':['fictional']}):
            bad=copy.deepcopy(rs);bad[0].update(mutation)
            with self.assertRaises(ValueError):validate(bad,[w],['A'],[2048])

if __name__=='__main__':unittest.main()
