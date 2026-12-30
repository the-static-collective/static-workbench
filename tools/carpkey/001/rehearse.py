#!/usr/bin/env python3
"""Five historical locks, shared exact-byte shelf, local synthetic specimens only."""
import json,sys,tempfile,subprocess,hashlib,shutil,os,copy
from pathlib import Path
import keyring as k
ROOT=k.ROOT
def ck(x,msg):
 if not x:raise AssertionError(msg)
def program(inputs,tokens):return {'schema':'carpstem.program/v1','inputs':inputs,'tokens':tokens}
def ex(values,expected):return {'values':values,'expected':expected}
def refuse(fn):
 try:fn()
 except (ValueError,AssertionError,OSError):return 'refused'
 raise AssertionError('negative control accepted')
def native(*arguments):return json.loads(k.run(arguments))
def trial(base):
 base=Path(base).absolute();base.mkdir()
 receipt={'schema':'carpkey.rehearsal/v1','source':k.verify(),'locks':[],'controls':{},'authority':'none'}
 controls=receipt['controls'];locks=receipt['locks']
 # 1. HOUSE's held instrument shelf: native TEACHME -> Capillary -> recovered lexicon -> actual execution.
 d=k.find('human-terminal.local-files');ck(d['status']=='HELD_EXACT_SOURCE_CANDIDATE','TEACHME route')
 ck(k.find('teachme.discover')['status']=='HELD_EXACT_SOURCE_CANDIDATE','native CANNON declaration')
 controls['not_carried']=k.find('readme.demo')['portable_status'];ck(controls['not_carried']=='HOLD_SOURCE_NOT_CARRIED','missing portable source was mislabeled')
 controls['incomplete_discovery_not_absence']=k.find('unlisted.capability')['gap_route'];ck(controls['incomplete_discovery_not_absence']=='HOLD_INCOMPLETE_DISCOVERY','absence misclaim')
 human=base/'human';k.recover(d['portable_group'],human)
 r=k.node('bridge.mjs','lexicon',human);ck(r['result']['duplicates']==[['first.txt','second.txt']],'duplicate fixture')
 locks.append({'id':'HOUSE-039','before':'recoverable shelf limited to one executable; native CANNON traversal and lexicon crossing outstanding','status':'NARROW_PASS','result':r,'source':d['candidate'],'limit':'companion shelf; not installed into HOUSE UI'})
 # 2. Deep Glean metadata is not content; selected source crosses exact blob and SHA.
 rel=base/'rel';k.recover('relatte',rel);jcs=base/'dependency';k.recover('jcs',jcs);shutil.move(str(jcs/'node_modules'),rel/'node_modules');jcs.rmdir()
 k.verify_group('relatte',rel);k.verify_group('jcs',rel)
 m=k.node('bridge.mjs','metadata',rel,ROOT/'MANIFEST.json',human,'human','static_workbench/web/living-lexicon.js')
 ck(m['native_metadata']['entries'][0]['level']=='metadata','not metadata')
 bad=base/'bad';shutil.copytree(human,bad);p=bad/'static_workbench/web/living-lexicon.js';p.write_bytes(p.read_bytes()+b'\n')
 controls['metadata_same_path_changed_bytes']=refuse(lambda:k.node('bridge.mjs','metadata',rel,ROOT/'MANIFEST.json',bad,'human','static_workbench/web/living-lexicon.js'))
 locks.append({'id':'RELATTE-SPAWN-026','before':'metadata-only discovery; no content verification','status':'NARROW_PASS','result':m,'limit':'selected pinned local Git file, not general provider/OAuth or content search'})
 # 3. Actually recover two independent Appleseed worlds, show old solver cannot infer clipped allocation.
 apple=base/'apple';k.recover('apple',apple)
 a=native(sys.executable,apple/'garden.py','spawn',base/'Garden-A','Garden-A')
 b=native(sys.executable,apple/'garden.py','spawn',base/'Garden-B','Garden-B')
 ids=(a['world']['id'],b['world']['id']);ck(ids[0]!=ids[1],'independent worlds')
 # independently specified reference function, not learned from program
 prior=[[0,0],[4,0],[8,4],[20,12]]
 legacy=json.loads(k.run([sys.executable,'-c','import json,cultivate;print(json.dumps(cultivate.candidates({"domain":[0,30],"examples":'+repr(prior)+'})))'],cwd=apple))
 ck(legacy==[],'original solver unexpectedly covers specimen')
 pr=program(['int'],['arg0',{'int':4},'sub',{'int':0},'max',{'int':12},'min'])
 public=[ex([x],y) for x,y in prior];challenge=[ex([7],3),ex([16],12),ex([25],12)]
 parcel=k.parcel(pr,*ids,public);pf=base/'travel.json';k.write(pf,parcel);env=base/'crossing.json'
 seal=k.node('bridge.mjs','seal',rel,pf,env,*ids)
 receiver=base/'receiver';rec=k.node('bridge.mjs','receive',rel,receiver,pf,env,ids[1]);ck(rec['admitted']==[],'custody granted authority')
 # The signed receipt is not local admission; actual receiver holds exact bytes.
 retained=receiver/'payloads'/(rec['crossing']+'.bin');ck(retained.read_bytes()==pf.read_bytes(),'custody bytes')
 stem=base/'stem';k.recover('stem',stem)
 controls['no_confirm']=refuse(lambda:k.accept(stem,retained,ids[1],challenge,base/'denied',False))
 controls['wrong_recipient']=refuse(lambda:k.accept(stem,retained,ids[0],challenge,base/'wrong',True))
 controls['reused_public_as_private']=refuse(lambda:k.accept(stem,retained,ids[1],public[:2],base/'reuse',True))
 controls['bad_challenge']=refuse(lambda:k.accept(stem,retained,ids[1],[ex([7],900),ex([9],900)],base/'bad-challenge',True))
 invalid=copy.deepcopy(parcel);invalid['body']['program']['tokens']=['arg0','rm'];f=base/'tamper.json';k.write(f,invalid)
 controls['changed_parcel']=refuse(lambda:k.accept(stem,f,ids[1],challenge,base/'tamper',True))
 # rehash of invalid tokens is still refused by grammar
 invalid=k.parcel(program(['int'],['arg0','rm']),*ids,public);f2=base/'invalid-op.json';k.write(f2,invalid)
 controls['unknown_operation_even_with_digest']=refuse(lambda:k.accept(stem,f2,ids[1],challenge,base/'bad-op',True))
 native_before={p:k.sha(p.read_bytes()) for p in (base/'Garden-B').rglob('*') if p.is_file()}
 carrier=base/'carrier';admission=k.accept(stem,retained,ids[1],challenge,carrier,True)
 ck(all(k.sha(p.read_bytes())==v for p,v in native_before.items()),'native settlement content changed')
 tool=carrier/'tool';exe=lambda p,*v:k.run([p,*v]).strip()
 ck(exe(tool,11)=='7','new independent input')
 locks.append({'id':'APPLESEED-004','before':'bounded affine/ceil-div only','status':'PASS_BOUNDED','legacy_candidate_count':len(legacy),'native_world_ids':ids,'custody':rec,'local_admission':admission,'unseen_input_11':7,'limit':'separate typed program companion; no automatic induction of arbitrary compositions, actual community deployment or authentication'})
 # 4. Remove travel/carrier origin and recover a new executable from the inherited tissue.
 before=k.sha(tool.read_bytes())
 # Preserve exact trusted orchestration closure from shelf; the original source checkout is not passed to the fresh process.
 fresh=base/'fresh-orchestrator';k.recover('stem',fresh)
 shutil.rmtree(fresh/'carpstem/tissue');shutil.copytree(carrier/'tissue',fresh/'carpstem/tissue')
 shutil.rmtree(stem);shutil.rmtree(base/'Garden-A');pf.unlink();env.unlink()
 cold=k.node('bridge.mjs','cold',rel,receiver,rec['crossing']);ck(cold['admitted']==[],'cold authority drift')
 second=base/'second';direction=program(['int','int'],['arg0','arg1','sub',{'int':-1},'max',{'int':1},'min'])
 secondr=k.compile_program(fresh,direction,[ex([0,3],-1),ex([3,0],1),ex([2,2],0)],second,True)
 ck(k.sha(tool.read_bytes())==before,'parent changed')
 shutil.rmtree(carrier);ck(exe(second/'tool',-20,20)=='-1','descendant persisted')
 controls['existing_recovery_dest']=refuse(lambda:k.recover('stem',fresh))
 badstem=base/'badstem';shutil.copytree(fresh,badstem);(badstem/'carpstem/tissue/grammar.py').write_bytes(b'# altered')
 controls['tampered_tissue']=refuse(lambda:k.compile_program(badstem,direction,[ex([0,3],-1),ex([3,0],1)],base/'badstem-output',True))
 locks.append({'id':'CARPSTEM-003','before':'RAM-only guest, no persistent descendant cold boot; installed orchestration closure still outstanding','status':'PARTIAL_HOST_PASS','cold_custody':cold,'second_native':secondr,'parent_removed':True,'limit':'fresh processes and directories, not second VM boot, no claim of isolation or compiler-free reconstruction'})
 # 5. Foreign visual organ: combine independent native typed direction and actual GRAFT executable.
 graft=base/'graft';k.recover('graft',graft)
 v=k.node('bridge.mjs','visual',graft,second/'tool')
 ck(v['steps']==[1,-1],'native direction')
 locks.append({'id':'GRAFT-030','before':'bounded visual operator held; no generic source-ready foreign organ crossing; previous CARPSTEM 003 only fixed horizontal deltas','status':'NARROW_PASS','result':v,'limit':'bounded 2x2 synthetic raster; no private photographs, no arbitrary visual learning or semantic induction'})
 # Native original tests independent of the new glue.
 nt={}
 teach=base/'teach';k.recover('teach',teach)
 for label,command,cwd in [('CANNON TEACHME',['node','--test','tests/teachme.test.cjs'],teach),('reLATTE custody',['node','--test','test/material-custody.test.ts'],rel),('Deep Glean',['node','--test','experiments/lantern-commons-014/test_provider_inventory_026.mjs'],rel),('GRAFT',['node','--test','test/visual-grammar-030.test.mjs'],graft)]:
  out=k.run(command,cwd=cwd);nt[label]=out
 receipt['native_test_output']=nt
 receipt['summary']={'locks':len(locks),'narrow_or_bounded_pass':sum(l['status']!='PARTIAL_HOST_PASS' for l in locks),'partial_host_pass':1,'negative_controls':len(controls),'physical_or_production_actions':0}
 return receipt
if __name__=='__main__':
 out=Path(sys.argv[1] if len(sys.argv)>1 else 'REHEARSAL.json').absolute()
 with tempfile.TemporaryDirectory(prefix='carpkey-cold-') as tmp:
  result=trial(Path(tmp)/'rehearsal')
 k.write(out,result);print(json.dumps(result['summary'],indent=2))
