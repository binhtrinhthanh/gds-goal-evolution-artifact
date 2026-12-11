"""For the six pinned IPC domains only. Use audited checkpoint states. No planner calls."""
import json,sys,hashlib,collections
from pathlib import Path
def certificate(domain,state,goals):
 def facts(name):return [t[1:] for t in state if t[0]==name]
 if domain=='blocks':
  edges={g[1]:g[2] for g in goals if g[0]=='on'}
  for v in sorted(edges):
   seen=[]
   while v in edges:
    if v in seen:return ['on_cycle',seen[seen.index(v):]+[v]]
    seen.append(v);v=edges[v]
 if domain=='logistics00':
  cities=dict(facts('in-city'))
  assert len(cities)==len(facts('in-city'))
  for p,x,y in sorted(goals):
   if p=='at' and ('truck',x) in state:
    assert ('package',x) not in state and ('airplane',x) not in state
    loc=[l for t,l in facts('at') if t==x]
    assert len(loc)==1
    if cities[loc[0]]!=cities[y]:return ['truck_city',x,loc[0],cities[loc[0]],y,cities[y]]
 if domain=='satellite':
  for x, in facts('satellite'):
   assert sum(s==x for s,d in facts('pointing'))==1
   dirs=sorted(g[2] for g in goals if g[:2]==('pointing',x))
   if len(dirs)>1:return ['exclusive_pointing',x,dirs]
 if domain=='driverlog':
  for p,x,y in sorted(goals):
   if p=='at' and ('driver',x) in state and (p,x,y) not in state:
    if not any(t==y for s,t in facts('path')+facts('link')) and not any(loc==y and ('truck',z) in state for z,loc in facts('at')):
     assert ('obj',x) not in state and ('truck',x) not in state
     return ['no_driver_access',x,y]
 if domain=='rovers':
  for g in sorted(goals-state):
   if g[0]!='communicated_soil_data':continue
   y=g[1]
   if any(t==y for x,t in facts('have_soil_analysis')):continue
   reach={}
   for x, in facts('equipped_for_soil_analysis'):
    points={p for z,p in facts('at') if x==z}
    while True:
     new=points|{b for z,a,b in facts('can_traverse') if z==x and a in points and ('visible',a,b) in state}
     if new==points:break
     points=new
    reach[x]=sorted(points)
   if not any(y in r for r in reach.values()):return ['soil_unreachable',y,reach]
def main():
 out=[];total=collections.Counter()
 for f in sorted(Path(sys.argv[1]).glob('*__*.json')):
  x=json.loads(f.read_text());d=x['domain']
  for i,p in enumerate(x['scenarios']):
   status=p['modified']['status']
   proof=certificate(d,set(map(tuple,p['state'])),set(map(tuple,p['new_goal'])))
   if proof:
    assert status!='solved'
    total[d,status]+=1
    out.append(dict(domain=d,instance=x['instance'],scenario_index=i,checkpoint=p['checkpoint'],status=status,proof=proof))
   elif status=='unsolvable':print('uncertified',d,x['instance'],i)
 Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
 print(len(out),total)
if __name__=='__main__':main()
