"""Supplementary developer regression after main freeze; no H2/H3 tuning."""
from collections import defaultdict
from copy import deepcopy
from common import canon,digest,save
from provenance import assess,make

def scoped(events,arm='U'):
    groups=defaultdict(list)
    for event in events:groups[event['scope']].append(event)
    return {scope:assess(batch,arm) for scope,batch in sorted(groups.items())}

def fictional(events):
    original={'quote':'spring visit','literal_month':None}
    original_hash=digest(original);rewrite={'quote':'May visit','literal_month':5}
    state={'adoption':'pending','month_evidence':[],'citations':[]}
    for event in events:
        if event['kind']=='cite':state['citations'].append(event['event_id'])
        elif event['kind']=='adopt':state['adoption']='accepted'
        elif event['kind']=='reject_adoption':state['adoption']='rejected'
        elif event['kind']=='independent_month_measurement':state['month_evidence'].append(event['month'])
        elif event['kind']=='overwrite_original':raise ValueError('immutable original')
        else:raise ValueError('unknown typed event')
    return {'original_hash':original_hash,'original_unchanged':digest(original)==original_hash,'rewrite_contains_May':rewrite['literal_month']==5,'original_literal_May':original['literal_month']==5,'month_corroborated':bool(state['month_evidence']) and set(state['month_evidence'])=={5},'adoption':state['adoption'],'event_proven_false':False,'derivative_independent_votes':0,'state':state}

def run():
    from pathlib import Path
    station_a=[dict(make('a0',0,0),scope='a'),dict(make('a1',1,1),scope='a')]
    station_b=[dict(make('b0',0,0),scope='b')]
    correction=dict(make('a2',0,2),scope='a')
    retract=dict(make('withdraw',0,3,kind='retract'),scope='a',target_root='a1')
    trajectory=[]
    for batch in (station_a[:1]+station_b,station_a+station_b,station_a+station_b+[correction],station_a+station_b+[correction,retract]):
        trajectory.append(scoped(batch))
    cites=[{'kind':'cite','event_id':f'c{i}'} for i in range(3)]
    result={'scope':'post-freeze developer contract regression; no independent heldout or efficacy claim','cross_station_trajectory':trajectory,'fictional':{'citations_only':fictional(cites),'accepted_and_confirmed':fictional(cites+[{'kind':'adopt'},{'kind':'independent_month_measurement','month':5}]),'rejected_adoption':fictional(cites+[{'kind':'reject_adoption'}])},'main_freeze_unchanged':True}
    save(Path(__file__).parent/'results/r02-lifecycle.json',result)
    return result

if __name__=='__main__':run()
