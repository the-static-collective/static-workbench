"""Explicit local Guild return-event consumer. No live Site, remote agent or automatic witness approval."""
import argparse,importlib.util,json,sys,time
from pathlib import Path
import locksmith as l
def resume(db,task,memory,out,*,confirm=False,learn=False,budget=2):
 l.need(confirm,'explicit local Guild action required');l.need(Path(db).is_file() and not Path(out).exists(),'existing local ledger and fresh receipt required')
 t=l.validate(task)
 with l.environment() as (root,k,f):
  src=root/'CARPKEY-001/guild/guild.py';spec=importlib.util.spec_from_file_location('native_guild',src);native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
  g=native.Guild(db)
  try:
   state,head,n=g.replay();q=state['quests'].get(t['id'])
   l.need(q is not None and q['status']=='OPEN' and q['kind']=='compute','quest not returned and ready')
   relevant=[e for e in state['log'] if e['data'].get('id')==t['id'] or e['data'].get('quest',{}).get('id')==t['id']]
   l.need(relevant and relevant[-1]['op']=='review' and relevant[-1]['data']['verdict']=='return','requires an actual returned-review event')
   last=native.digest(relevant[-1]);actor='locksmith'
   if actor not in state['agents']:g.record(actor,'join',{'name':'Locksmith · local CARPKEY runner','role':'agent','skill':'builder'})
   else:l.need(state['agents'][actor]['role']=='agent','existing locksmith role mismatch')
   g.record(actor,'claim',{'id':t['id'],'seconds':600})
   try:
    r=l.solve(t,memory,learn=learn,confirm=True,budget=budget);r['guild_return_event']=last;l.save(out,r)
    if r['status']=='VERIFIED_BOUNDED_RESULT':
     g.record(actor,'submit',{'id':t['id'],'receipt':{'finding':'CARPKEY reopened this bounded returned quest through '+r['route']+'. Actual probe and independent fixture checks passed.','evidence':[{'kind':'EXECUTED_TEST','source':'receipt-sha256:'+l.digest_file(out),'claim':f"{r['actual_probe_count']} actual readiness probes; {r['actual_attempt_count']} tool attempts; {', '.join(r['keys_recruited'])}. Local bounded result, not human/production witness."}],'missing':['Independent witness review','Real-world use beyond this bounded fixture'],'next':'Review the receipt and rerun with independent examples if appropriate.','boundary':'No automatic acceptance, external contact, deployment or physical action.'}})
    else:g.record(actor,'release',{'id':t['id']})
   except:
    try:g.record(actor,'release',{'id':t['id']})
    except ValueError:pass
    raise
   s=g.export();l.need(s['events'][:n]==state['log'],'Guild history changed')
   return {'return_event':last,'previous_head':head,'current_head':s['head'],'previous_events':n,'current_events':s['event_count'],'quest_state':next(q for q in s['quests'] if q['id']==t['id'])['state'],'result':r['status'],'receipt_sha256':l.digest_file(out),'live_board_changed':False}
  finally:g.db.close()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);p.add_argument('task',type=Path);p.add_argument('receipt',type=Path);p.add_argument('--memory',type=Path,default=Path('locksmith-memory.sqlite'));p.add_argument('--confirm',action='store_true');p.add_argument('--learn',action='store_true');a=p.parse_args()
 l.need(a.confirm,'explicit local Guild action required')
 m=l.Memory(a.memory,readonly=not a.learn)
 try:r=resume(a.db,l.load(a.task),m,a.receipt,confirm=a.confirm,learn=a.learn)
 finally:m.close()
 print(json.dumps(r,indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,OSError,KeyError) as e:print('HOLD:',e,file=sys.stderr);sys.exit(2)
