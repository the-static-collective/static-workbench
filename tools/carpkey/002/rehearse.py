"""Train, freeze, compare on real bounded native tasks, and resume an actual fictional Guild return."""
import copy,importlib.util,json,os,shutil,sqlite3,sys,tempfile,time,subprocess
from pathlib import Path
import locksmith as l
import guild_return,dispatch
R=l.ROOT
def ck(x,m):
 if not x:raise AssertionError(m)
def ex(v,y):return {'values':[v],'expected':y}
def clip(id,a,b):
 f=lambda x:min(max(x-a,0),b)
 return {'schema':l.SCHEMA,'id':id,'kind':'arithmetic','capability':'stem.compose','failure':'NO_RECIPE','program':{'schema':'carpstem.program/v1','inputs':['int'],'tokens':['arg0',{'int':a},'sub',{'int':0},'max',{'int':b},'min']},'examples':[ex(x,f(x)) for x in (0,a,a+3,a+b+5)],'challenges':[ex(x,f(x)) for x in (a+1,a+b,a+b+7)],'origin':'1'*32,'recipient':'2'*32}
def affine(id):
 t=clip(id,4,12);t['program']['tokens']=['arg0',{'int':3},'mul',{'int':2},'add'];t['examples']=[ex(x,3*x+2) for x in (0,2,5)];t['challenges']=[ex(x,3*x+2) for x in (7,11)];return t
def filetask(id,failure):return {'schema':l.SCHEMA,'id':id,'kind':'files','capability':'human-terminal.local-files','failure':failure}
def summary(r):return {k:r.get(k) for k in ('task','family','status','route','actual_probe_count','actual_attempt_count','keys_recruited','influence_trace','steps')}
def refuse(fn):
 try:fn()
 except (ValueError,AssertionError,sqlite3.Error):return 'refused'
 raise AssertionError('negative control accepted')
def trial(p):
 p=Path(p);p.mkdir();db=p/'memory.sqlite';memory=l.Memory(db)
 receipts={'schema':'carpkey.locksmith-rehearsal/v1','source_manifest_sha256':l.DONOR_ANCHOR,'training':[],'comparison':[],'controls':{},'authority':'none'}
 c=receipts['controls']
 # Real native old candidate enumeration returns no recipe; new native compile succeeds.
 train=clip('training-clamp',4,12);t=l.solve(train,memory,confirm=True,learn=True,influence=False)
 ck(t['status']=='VERIFIED_BOUNDED_RESULT' and t['route']=='b_native' and t['actual_probe_count']==2,'training fixture')
 ck(t['steps'][0]['probe']['details']['candidate_count']==0,'old source was not blocked')
 receipts['training'].append(summary(t))
 # A different public training set falsely suggests a unique affine; withheld examples disconfirm it.
 t2=clip('training-deceptive-linear',5,9);t2['examples']=[ex(x,x-5) for x in (6,7,8)];t2['challenges']=[ex(0,0),ex(22,9)]
 d=l.solve(t2,memory,confirm=True,learn=True,influence=False)
 ck(d['steps'][0]['probe']['observed_ready'] and not d['steps'][0]['attempt']['verified'] and d['status']=='VERIFIED_BOUNDED_RESULT','negative generalization not detected')
 receipts['training'].append(summary(d))
 # Source recovery: actual absent local source versus restored native lexicon. Learn separate context.
 ft=filetask('archive-report-training','SOURCE_UNAVAILABLE');r=l.solve(ft,memory,confirm=True,learn=True,influence=False,local=p/'absent')
 ck(r['route']=='b_recover' and r['actual_probe_count']==2,'file recovery');receipts['training'].append(summary(r))
 rows,head=memory.replay();memory.close();frozen=l.digest_file(db);receipts['training_cut']={'events':len(rows),'head':head,'db_sha256':frozen}
 # No training during held-out evaluation. Same action set, same budgets, exact same task data each pair.
 cold=l.Memory(db,readonly=True);ck(cold.replay()[1]==head,'cold replay')
 for task in (clip('future-clamp-a',7,15),clip('future-clamp-b',3,19),clip('future-clamp-c',11,8),filetask('future-file-report','SOURCE_UNAVAILABLE'),affine('unrelated-affine')):
  a=l.solve(task,cold,confirm=True,influence=False,local=p/'not-installed')
  b=l.solve(task,cold,confirm=True,influence=True,local=p/'not-installed')
  ck(a['status']==b['status']=='VERIFIED_BOUNDED_RESULT','both policies must solve')
  receipts['comparison'].append({'case':task['id'],'baseline':summary(a),'learned':summary(b)})
 ck(l.digest_file(db)==frozen,'frozen comparison edited memory')
 # No cross-family favoritism: unseen affine path remains the native legacy one.
 last=receipts['comparison'][-1];ck(last['learned']['route']==last['baseline']['route']=='a_legacy','unrelated task poisoned')
 ck(not any(x['evidence_refs'] for x in last['learned']['influence_trace'].values()),'cross-family memory leak')
 # A runtime disappearance is observed fresh even though native route won before.
 rt=l.solve(clip('unavailable-compiler',8,11),cold,confirm=True,influence=True,runtime=False);ck(rt['status']=='HOLD_NO_VERIFIED_ROUTE','memory overruled unavailable runtime');c['runtime_disappeared']=summary(rt)
 denied=l.solve(clip('no-local-permission',5,9),cold,confirm=False,influence=True);ck(denied['actual_probe_count']==0 and denied['status']=='HOLD_LOCAL_CONFIRMATION_REQUIRED','permission crossed');c['permission']=denied['status']
 unknown={'schema':l.SCHEMA,'id':'new-unknown','kind':'unknown','capability':'unknown.capability','failure':'UNRESOLVED'};u=l.solve(unknown,cold,confirm=True);ck(u['status']=='HOLD_DISCOVERY_INCOMPLETE','unknown invented');c['unknown_not_absence']=u['status']
 wrong=clip('bad-challenge',5,9);wrong['challenges']=[ex(6,999),ex(24,888)];q=l.solve(wrong,cold,confirm=True,influence=True);ck(q['status']=='HOLD_NO_VERIFIED_ROUTE','wrong expected accepted');c['wrong_challenge']=q['status']
 invalid=clip('bad-code',4,12);invalid['program']['tokens']=['arg0','shell("rm")'];bad=l.solve(invalid,cold,confirm=True);ck(bad['status']=='HOLD_NO_VERIFIED_ROUTE','unknown code ran');c['unknown_code']=bad['status']
 duplicate=clip('duplicate-test',4,12);duplicate['challenges']=duplicate['examples'][:2];c['reused_challenge']=refuse(lambda:l.solve(duplicate,cold,confirm=True))
 # Actual altered local source: proof selects a fresh exact copy without editing the damaged file.
 with l.environment() as (root,k,m):
  stale=p/'stale';k.recover('human',stale);f=stale/'static_workbench/web/living-lexicon.js';f.write_bytes(f.read_bytes()+b'\n');before=l.digest_file(f)
 r=l.solve(filetask('stale-source','STALE_SOURCE'),cold,confirm=True,local=stale)
 ck(r['route']=='b_recover' and l.digest_file(f)==before,'fresh recovery overwrote stale source');c['stale_source_preserved']=summary(r)
 # Genuine signed reLATTE HOLD, typed transport, native compile, separate private challenge.
 travel=clip('travel-clamp',9,13);travel['kind']='travel'
 tr=l.solve(travel,cold,confirm=True,influence=True,artifacts=p/'travel-output');ck(tr['artifact_retained'] and (p/'travel-output/carrier/tool').is_file(),'artifact not retained');ck(tr['status']=='VERIFIED_BOUNDED_RESULT' and set(tr['keys_recruited'])=={'DISCOVER','RECOVER','TRANSLATE','COMPOSE','VERIFY'},'five-key route')
 receipts['travel']=summary(tr);receipts['travel']['retained_verified_carrier']=True
 # Independently call retained C binary after generator's temporary working folder has disappeared.
 output=subprocess.check_output([str(p/'travel-output/carrier/tool'),'11'],text=True).strip();ck(output=='2','retained carrier cannot cold execute');c['retained_carrier_cold_output']=output
 # Return from a genuine native Guild REVIEW, produced by an actual bounded failure.
 task=clip('returned-quest',8,14)
 fail=l.solve(task,cold,confirm=True,budget=1,influence=False)
 ck(fail['status']=='HOLD_NO_VERIFIED_ROUTE','first attempt did not actually fail')
 with l.environment() as (root,k,m):
  src=root/'CARPKEY-001/guild/guild.py';s=importlib.util.spec_from_file_location('guild_fixture',src);mod=importlib.util.module_from_spec(s);s.loader.exec_module(mod)
  world=p/'guild-seed.json';l.save(world,{'schema':'reclamation.guild-world/v1','title':'Fictional locksmith rehearsal','mission':'Bounded local proof','context':[],'districts':[],'quests':[{'id':task['id'],'district':'crossing','title':'Returned clipped allocation quest','kind':'compute','skill':'builder','requires':[],'goal':'Recover a bounded allocation calculation.','acceptance':'Independent held-out local examples; no external effect.','effort':2}]})
  ledger=p/'guild.sqlite';g=mod.Guild(ledger,world);g.record('fixture-builder','join',{'name':'Fictional builder','role':'agent','skill':'builder'});g.record('fixture-witness','join',{'name':'Fictional witness','role':'witness','skill':'review'});g.record('fixture-builder','claim',{'id':task['id'],'seconds':600});g.record('fixture-builder','submit',{'id':task['id'],'receipt':{'finding':'Actual first test held because no old recipe matched within one probe.','evidence':[{'kind':'EXECUTED_TEST','source':'sha256:'+l.sha(fail),'claim':'One real native preflight failed; no success claim.'}],'missing':['A different admitted local instrument.'],'next':'Return the quest for a different strategy.','boundary':'Fictional review rehearsal.'}});g.record('fixture-witness','review',{'id':task['id'],'verdict':'return','reason':'Fixture verifier observes no successful test; select a distinct route.'});g.db.close()
 results=p/'returned';results.mkdir();polled=dispatch.poll(ledger,{task['id']:task},cold,results,confirm=True);ck(polled['observed_returned']==1 and polled['results'][0]['state']=='REVIEW','Guild dispatcher did not get verified return')
 rp=results/polled['results'][0]['receipt'];recovered=l.load(rp,2_000_000);gr={'quest_state':polled['results'][0]['state'],'receipt_sha256':l.digest_file(rp)}
 receipts['guild']={'initial_failed':summary(fail),'native_dispatch':polled,'recovered_result':summary(recovered),'simulated_roles':True,'live_board_changed':False}
 second=dispatch.poll(ledger,{task['id']:task},cold,results,confirm=True);ck(second['observed_returned']==0 and not second['results'],'duplicate return processed');c['no_duplicate_return']='poll ignored reviewed quest'
 cold.close()
 # Alter a COPY, not original memory. Integrity gate refuses.
 damaged=p/'damaged.sqlite';shutil.copyfile(db,damaged);conn=sqlite3.connect(damaged);conn.execute("update evidence set body=replace(body,'not_ready','ready') where seq=1");conn.commit();conn.close()
 m=l.Memory(damaged,readonly=True);c['tampered_memory']=refuse(m.replay);m.close()
 ck(l.digest_file(db)==frozen,'held-out test wrote training memory')
 baseline=sum(x['baseline']['actual_probe_count'] for x in receipts['comparison']);learned=sum(x['learned']['actual_probe_count'] for x in receipts['comparison'])
 ck(learned<baseline,'learning failed to save probes')
 receipts['summary']={'training_tasks':len(receipts['training']),'future_tasks':len(receipts['comparison']),'baseline_probes':baseline,'learned_probes':learned,'saved_probes':baseline-learned,'baseline_solved':len(receipts['comparison']),'learned_solved':len(receipts['comparison']),'controls':len(c),'travel_five_keys':True,'guild_state':gr['quest_state'],'training_frozen':True,'time_comparison_not_claimed':True,'real_world_acceptance':False}
 return receipts
if __name__=='__main__':
 out=Path(sys.argv[1] if len(sys.argv)>1 else 'REHEARSAL.json').absolute()
 with tempfile.TemporaryDirectory(prefix='locksmith-rehearsal-') as tmp:result=trial(Path(tmp)/'trial')
 l.save(out,result);print(json.dumps(result['summary'],indent=2))
