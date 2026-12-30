"""Poll a selected local native Guild ledger for returned, mapped quests. Bounded and opt-in."""
import argparse,importlib.util,json,sys,time
from pathlib import Path
import locksmith as l
import guild_return
def inspect(db,tasks):
 l.need(Path(db).is_file(),'existing selected Guild required')
 with l.environment() as (root,k,f):
  src=root/'CARPKEY-001/guild/guild.py';spec=importlib.util.spec_from_file_location('native_guild_dispatch',src);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  g=mod.Guild(db)
  try:
   s,h,n=g.replay();returned={}
   for qid,q in s['quests'].items():
    if q['status']!='OPEN' or q['kind']!='compute':continue
    relevant=[e for e in s['log'] if e['data'].get('id')==qid or e['data'].get('quest',{}).get('id')==qid]
    if relevant and relevant[-1]['op']=='review' and relevant[-1]['data']['verdict']=='return':
     returned[qid]={'return_event':mod.digest(relevant[-1]),'mapped':qid in tasks}
   return returned
  finally:g.db.close()
def poll(db,taskmap,memory,results,*,confirm=False,learn=False):
 l.need(confirm,'explicit local dispatcher confirmation required')
 l.need(type(taskmap)==dict and len(taskmap)<=32,'bounded task map')
 for qid,t in taskmap.items():l.need(l.validate(t)['id']==qid,'task/quest identity mismatch')
 results=Path(results);l.need(results.is_dir(),'existing receipt output directory')
 returned=inspect(db,taskmap);rows=[]
 for qid,info in sorted(returned.items()):
  if not info['mapped']:
   rows.append({'id':qid,'state':'HOLD_NO_TYPED_TASK','return_event':info['return_event']});continue
  receipt=results/(qid+'-'+info['return_event'][:16]+'.json')
  if receipt.exists():
   rows.append({'id':qid,'state':'HOLD_ALREADY_PROCESSED_RETURN','return_event':info['return_event']});continue
  try:
   r=guild_return.resume(db,taskmap[qid],memory,receipt,confirm=True,learn=learn)
   rows.append({'id':qid,'state':r['quest_state'],'receipt':receipt.name,'result':r['result']})
  except (ValueError,OSError) as e:rows.append({'id':qid,'state':'HOLD','reason':str(e)[:300]})
 return {'schema':'carpkey.dispatch/v1','observed_returned':len(returned),'results':rows,'authority':'local bounded execution only','automatic_acceptance':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);p.add_argument('taskmap',type=Path);p.add_argument('results',type=Path);p.add_argument('--memory',type=Path,default=Path('locksmith-memory.sqlite'));p.add_argument('--confirm',action='store_true');p.add_argument('--learn',action='store_true');p.add_argument('--polls',type=int,default=1);p.add_argument('--interval',type=int,default=10);a=p.parse_args()
 l.need(a.confirm,'explicit local dispatcher confirmation required');l.need(1<=a.polls<=30 and 2<=a.interval<=60,'poll budget')
 m=l.Memory(a.memory,readonly=not a.learn)
 try:
  taskmap=l.load(a.taskmap,256_000)
  for i in range(a.polls):
   print(json.dumps(poll(a.db,taskmap,m,a.results,confirm=True,learn=a.learn)),flush=True)
   if i+1<a.polls:time.sleep(a.interval)
 finally:m.close()
if __name__=='__main__':
 try:main()
 except (ValueError,OSError,KeyError) as e:print('HOLD:',e,file=sys.stderr);sys.exit(2)
