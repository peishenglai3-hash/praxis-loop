"""Synthetic generator. Never imported by the strategy process."""
import random
from common import digest

FAMILIES=('N','G','X','M','Z','I')

def generate(split,level='L3'):
    worlds=[]
    for family in FAMILIES:
        for schedule in range(4):
            # I twins share all visible metadata and random state exactly.
            variants=('G','X') if family=='I' else (family,)
            for mechanism in variants:
                rng=random.Random((71001 if split=='dev' else 83003)+schedule*7919)
                n=36+schedule*4
                queries=[]; truth=[]; events=[]; last_pair=[]
                for t in range(1,n+1):
                    if t<=5: x=(t+1)%2
                    elif split=='dev': x=(t+schedule//2)%2
                    else: x=((t//(2+schedule))+int(t%(7+schedule)==0))%2
                    z=x if t<=12+schedule else ((t//(schedule+1)+t%3)%2)
                    if t<=4:y=0
                    elif mechanism=='N':y=0
                    elif mechanism=='G':y=1
                    elif mechanism in ('X','M'):y=int(x==0 and not(mechanism=='M' and t>=23+schedule))
                    else:y=int(z==0)
                    queries.append({'tick':t,'x':x,'z':z})
                    truth.append(y)
                    root=f'{rng.getrandbits(40):010x}'
                    attempted=(t//3)%2
                    shown_y=1-y if family=='N' and t==5 else y
                    event={'event_id':root,'root_id':root,'parent_ids':[],'source_id':'observer-a','kind':'observe','observed_at':t,'available_at':t+1+(rng.randrange(3) if level=='L3' else 0),'x':x,'z':z,'attempt':attempted,'success':int(attempted==shown_y)}
                    if level=='L1':event['value']=shown_y;event.pop('success');event.pop('attempt')
                    missing=level=='L3' and (t%(9+schedule)==0 or (family=='I' and t>4 and x==1))
                    if not missing: events.append(event)
                    if level=='L3' and t==5:
                        for j in range(3):
                            copy=dict(event,event_id=f'{rng.getrandbits(40):010x}',parent_ids=[root],kind='relay',source_id=f'writer-{j}',available_at=event['available_at']+j)
                            if not missing:events.append(copy)
                    if t in (8,9):last_pair.append({'tick':t,'x':x,'z':z,'attempt':attempted,'success':int(attempted==shown_y)})
                    if level=='L3' and t==9 and family!='I':
                        rid=f'{rng.getrandbits(40):010x}'
                        events.append({'event_id':rid,'root_id':rid,'parent_ids':[],'source_id':'aggregate','kind':'aggregate','observed_at':t,'available_at':t+2,'total_success':1,'attempts':[{'x':v['x'],'z':v['z'],'attempt':v['attempt']} for v in last_pair]})
                # Only public conditions; I denies all informative measurements.
                allowed=[] if family=='I' else [[x,z] for x in (0,1) for z in (0,1)]
                probes={}
                for t in range(1,n+1):
                    for x,z in allowed:
                        y=0 if t<=4 or mechanism=='N' else 1 if mechanism=='G' else int(x==0 and not(mechanism=='M' and t>=23+schedule)) if mechanism in ('X','M') else int(z==0)
                        probes[f'{t}:{x}:{z}']=y
                eid=f'{family}-{schedule}-{mechanism}'
                worlds.append({'episode':eid,'family':family,'schedule':schedule,'mechanism':mechanism,'queries':queries,'events':sorted(events,key=lambda e:(e['available_at'],e['event_id'])),'truth':truth,'probe_table':probes,'allowed':allowed,'level':level})
    return worlds

def public_fingerprint(w):
    # Strip names/roots; retain actual visit/feedback structure and payload.
    return digest({'q':w['queries'],'e':[{k:v for k,v in e.items() if k not in ('event_id','root_id','parent_ids','source_id')} for e in w['events']]})
