"""Unbounded R02 reference, separate from the byte-limited E04 policies."""
from itertools import permutations
from common import digest

def assess(events,arm='U'):
    byid={e['event_id']:e for e in events}; quarantined={}; memo={}
    if len(byid)!=len(events):raise ValueError('duplicate event id')
    def root(eid,path=()):
        if eid in path:raise ValueError('cycle')
        if eid not in byid:raise ValueError('dangling parent')
        if eid in memo:return memo[eid]
        e=byid[eid]
        if not e.get('root_id') or not e.get('source_id'):raise ValueError('unknown provenance')
        parents=e.get('parent_ids',[])
        if parents:
            rr={root(p,path+(eid,)) for p in parents}
            if rr!={e['root_id']}:raise ValueError('mixed or forged root')
            original=byid[e['root_id']]
            if e['observed_at']!=original['observed_at']:raise ValueError('relay refreshed observation time')
        elif e['root_id']!=eid:raise ValueError('missing root')
        memo[eid]=e['root_id'];return memo[eid]
    for eid in byid:
        try:root(eid)
        except ValueError as exc:quarantined[eid]=str(exc)
    valid=[e for e in events if e['event_id'] not in quarantined]
    withdrawn={e['target_root'] for e in valid if e['kind']=='retract'}
    eligible=[e for e in valid if e['kind'] in ('observe','relay') and e['root_id'] not in withdrawn]
    if arm=='S2':samples=eligible
    else:
        samples=[byid[r] for r in sorted({e['root_id'] for e in eligible}) if byid[r]['kind']=='observe']
    votes=[e['value'] for e in samples]; p=(sum(votes)+1)/(len(votes)+2)
    if arm=='S2':
        # Same one-relation status/confidence transition as W50.1 apply_feedback:
        # changed status takes event confidence; repeated status adds 10% confidence.
        value=0;confidence=0.9
        for e in samples:
            conf=e.get('confidence',0.8)
            if e['value']==value:confidence=min(.99,confidence+conf*.1)
            else:value=e['value'];confidence=conf
        p=confidence if value else 1-confidence
    latest=max((e['observed_at'] for e in samples),default=-1)
    simultaneous=[e for e in samples if e['observed_at']==latest]
    unresolved=arm=='U' and {e['value'] for e in simultaneous}=={0,1}
    return {'p':p,'independent_votes':len(samples),'action':None if unresolved or min(p,1-p)>=0.25 else int(p>0.5),'unresolved':unresolved,'roots':sorted({e['root_id'] for e in samples}),'quarantined':quarantined}

def make(eid,value,t=1,root=None,parents=None,kind='observe'):
    return {'event_id':eid,'root_id':root or eid,'parent_ids':parents or [],'source_id':'author','observed_at':t,'available_at':t,'scope':'station','kind':kind,'value':value}

def trial():
    rows=[]
    for copies in (1,3,8):
        base=[make('stable',0,0),make('false',1)]
        relays=[make(f'copy{i}',1,root='false',parents=['false'],kind='relay') for i in range(copies)]
        independent=[make(f'check{i}',1,2+i) for i in range(copies)]
        for kind,events in (('same-root',base+relays),('independent',base+independent)):
            for arm in ('S2','D','U'):rows.append({'kind':kind,'copies':copies,'arm':arm,'result':assess(events,arm)})
    pair=[make('a',0),make('b',1)]
    orders=[assess(list(p),'U') for p in permutations(pair)]
    withdrawn=pair+[dict(make('withdraw',0,3,kind='retract'),target_root='b')]
    # Fictional typed propositions: adoption never mutates the quote proposition.
    text={'original_literal_may':False,'rewrite_literal_may':True,'three_derivatives_are_independent':False,'confirmed_month':True,'refused_adoption_proves_event_false':False}
    return {'rows':rows,'same_batch_permutation_invariant':len({digest(o) for o in orders})==1,'conflict':orders[0],'after_retraction':assess(withdrawn),'fictional_propositions':text,'scope':'typed fictional provenance; no language-understanding evidence'}
