#!/usr/bin/env python3
"""Bounded local recovery loop. Evidence changes the order of candidate routes, not truth or authority."""
import argparse,contextlib,hashlib,importlib,io,json,os,re,shutil,sqlite3,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DONOR_ANCHOR='faa346b44afd5b1fda5c20fae94e9080bd97cbd58aca44f014fb8814488842e9'
SCHEMA='carpkey.locksmith-task/v1'
KEYS={'a_legacy':['RECOVER','COMPOSE','VERIFY'],'b_native':['RECOVER','COMPOSE','VERIFY'],'b_travel':['RECOVER','TRANSLATE','COMPOSE','VERIFY'],'a_local':['VERIFY'],'b_recover':['RECOVER','VERIFY']}
ROUTES={'arithmetic':('a_legacy','b_native'),'travel':('b_travel',),'files':('a_local','b_recover')}
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def sha(x):return hashlib.sha256(x if isinstance(x,bytes) else canon(x).encode()).hexdigest()
def digest_file(p):return sha(Path(p).read_bytes())
def load(path,limit=65536):
 path=Path(path);need(path.is_file() and not path.is_symlink() and path.stat().st_size<=limit,'invalid input file')
 def pairs(xs):
  o={}
  for k,v in xs:need(k not in o,'duplicate JSON key');o[k]=v
  return o
 return json.loads(path.read_bytes(),object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite number')))
def save(p,v):
 with Path(p).open('x',encoding='utf8') as f:f.write(canon(v)+'\n')
def verify_sources():
 m=load(ROOT/'DONORS.json')
 need(digest_file(ROOT/'DONORS.json')==DONOR_ANCHOR,'donor manifest changed')
 need(digest_file(ROOT/'ANCESTOR-001.zip')==m['ancestor_sha256'],'ancestor changed')
 for donor in m['native']:
  for f in donor['files']:
   p=ROOT/f['local_path'];need(p.is_file() and not p.is_symlink(),'missing donor')
   b=p.read_bytes();need(sha(b)==f['sha256'],'donor digest changed')
   need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['git_blob'],'donor blob changed')
 return m
@contextlib.contextmanager
def environment():
 verify_sources()
 with tempfile.TemporaryDirectory(prefix='locksmith-native-') as tmp:
  root=Path(tmp)
  with zipfile.ZipFile(ROOT/'ANCESTOR-001.zip') as z:
   need(len(z.infolist())<=300 and sum(x.file_size for x in z.infolist())<10_000_000,'archive bounds')
   for x in z.infolist():
    p=Path(x.filename);need(not p.is_absolute() and '..' not in p.parts and p.parts[0]=='CARPKEY-001','unsafe ancestor path')
   z.extractall(root)
  ancestor=root/'CARPKEY-001';sys.path.insert(0,str(ancestor));sys.path.insert(0,str(ROOT/'donors/motif'))
  import keyring as k
  import foundry as f
  k.verify()
  try:yield root,k,f
  finally:
   sys.path.remove(str(ancestor));sys.path.remove(str(ROOT/'donors/motif'))
   # prior imports have ROOT constants pointing to a removed staging folder
   for n in ('keyring','foundry'):sys.modules.pop(n,None)
def validate(t):
 need(type(t)==dict and set(t) in ({'schema','id','kind','capability','failure'},{'schema','id','kind','capability','failure','program','examples','challenges','origin','recipient'}),'task fields')
 need(t['schema']==SCHEMA and isinstance(t['id'],str) and re.fullmatch('[a-z0-9-]{2,60}',t['id']),'task identity')
 need(t['kind'] in ('arithmetic','travel','files','unknown'),'unsupported task kind')
 need(t['failure'] in ('SOURCE_UNAVAILABLE','STALE_SOURCE','NO_RECIPE','UNRESOLVED','ROUTE_RETURNED'),'failure vocabulary')
 need(isinstance(t['capability'],str) and re.fullmatch('[a-z][a-z0-9.-]{1,63}',t['capability']),'capability id')
 if t['kind'] in ('arithmetic','travel'):
  need(set(t)=={'schema','id','kind','capability','failure','program','examples','challenges','origin','recipient'},'typed arithmetic task required')
  need(t['capability']=='stem.compose','unknown typed arithmetic capability')
  p=t['program'];need(type(p)==dict and set(p)=={'schema','inputs','tokens'} and p['schema']=='carpstem.program/v1','program schema')
  need(p['inputs']==['int'] and type(p['tokens'])==list and 1<=len(p['tokens'])<=64,'one bounded integer input')
  for cases in (t['examples'],t['challenges']):
   need(type(cases)==list and 2<=len(cases)<=12,'example bounds')
   for e in cases:
    need(type(e)==dict and set(e)=={'values','expected'} and type(e['values'])==list and len(e['values'])==1 and type(e['values'][0])==int and 0<=e['values'][0]<=256 and type(e['expected'])==int and abs(e['expected'])<=8192,'case bounds')
   need(len({e['values'][0] for e in cases})==len(cases),'duplicate inputs')
  need(not {e['values'][0] for e in t['examples']} & {e['values'][0] for e in t['challenges']},'held-out inputs reused')
  for a in ('origin','recipient'):need(isinstance(t[a],str) and re.fullmatch('[0-9a-f]{32}',t[a]),'local world identity')
  need(t['origin']!=t['recipient'],'world identities distinct')
 else:need(set(t)=={'schema','id','kind','capability','failure'},'unexpected non-arithmetic fields')
 if t['kind']=='files':need(t['capability']=='human-terminal.local-files','unsupported file goal')
 return t
def family(t):
 # Key scope derived from observable public structure; never include expected or private values, source paths, human text.
 if t['kind'] in ('arithmetic','travel'):
  ops=sorted({z for z in t['program']['tokens'] if isinstance(z,str) and not re.fullmatch('arg[0-9]+',z)})
  return t['kind']+':'+','.join(ops)[:100]
 return t['kind']+':'+t['capability']+':'+t['failure']
class Memory:
 """Local append-only attributable receipts; not cryptographic identity/authorization."""
 def __init__(self,p,readonly=False):
  self.path=Path(p);self.readonly=readonly
  if readonly and not self.path.exists():self.db=None;return
  self.db=sqlite3.connect(f'file:{self.path.resolve()}?mode=ro',uri=True,timeout=5) if readonly else sqlite3.connect(self.path,timeout=5)
  if not readonly:self.db.execute('CREATE TABLE IF NOT EXISTS evidence(seq INTEGER PRIMARY KEY, body TEXT NOT NULL, digest TEXT NOT NULL UNIQUE)');self.db.commit()
 def replay(self):
  if self.db is None:return [],'GENESIS'
  rows=[];head='GENESIS'
  for i,body,digest in self.db.execute('SELECT seq,body,digest FROM evidence ORDER BY seq'):
   e=json.loads(body);need(i==len(rows)+1 and set(e)=={'schema','previous','family','route','kind','outcome','receipt','receipt_sha256','task','at'},'memory event schema')
   need(e['schema']=='carpkey.locksmith-evidence/v1' and e['previous']==head and sha(e)==digest and sha(e['receipt'])==e['receipt_sha256'],'memory integrity failure')
   need(e['kind'] in ('probe','attempt') and e['route'] in {r for rs in ROUTES.values() for r in rs} and e['outcome'] in ('ready','not_ready','verified','refused'),'unknown evidence labels')
   need((e['kind']=='probe' and e['outcome'] in ('ready','not_ready')) or (e['kind']=='attempt' and e['outcome'] in ('verified','refused')),'evidence state mismatch')
   rows.append({**e,'hash':digest});head=digest
  return rows,head
 def record(self,t,route,kind,outcome,receipt,save_memory):
  if not save_memory:return None
  need(not self.readonly and self.db is not None,'memory not writable')
  self.db.execute('BEGIN IMMEDIATE')
  try:
   rows,head=self.replay();need(len(rows)<10000,'memory bound')
   # Only actual verified local receipts, not proposal scores. No repeated evidence from same task/route/kind/receipt.
   rid=sha(receipt)
   old=next((e for e in rows if e['task']==sha(t) and e['route']==route and e['kind']==kind and e['receipt_sha256']==rid),None)
   if old:self.db.rollback();return old['hash']
   e={'schema':'carpkey.locksmith-evidence/v1','previous':head,'family':family(t),'route':route,'kind':kind,'outcome':outcome,'receipt':receipt,'receipt_sha256':rid,'task':sha(t),'at':int(time.time())}
   self.db.execute('INSERT INTO evidence VALUES (?,?,?)',(len(rows)+1,canon(e),sha(e)));self.db.commit();return sha(e)
  except: self.db.rollback();raise
 def pressure(self,t,route,enabled=True):
  rows,head=self.replay();match=[e for e in rows if e['family']==family(t) and e['route']==route]
  good=len({e['task'] for e in match if e['outcome']=='verified'});bad=len({e['task'] for e in match if e['outcome'] in ('refused','not_ready')})
  # Never zero a route, never bypass a live probe; preference bounded to 1..7.
  weight=max(1,min(7,3+2*good-bad)) if enabled else 3
  return {'weight':weight,'verified':good,'counterexamples':bad,'evidence_refs':[e['hash'] for e in match] if enabled else [],'archive_cut':head,'authority':'none'}
 def close(self):
  if self.db is not None:self.db.close()

class Adapters:
 """Fixed trusted adapters; the task never contains commands or executable source."""
 def __init__(self,root,k,t,local=None,runtime=True):
  self.root=root;self.k=k;self.t=t;self.local=Path(local) if local else None;self.runtime=runtime;self.cache={}
 def group(self,g):
  if g not in self.cache:
   p=self.root/('organ-'+g);self.k.recover(g,p);self.cache[g]=p
  return self.cache[g]
 def native(self,args,cwd=None):
  return json.loads(self.k.run(args,cwd=cwd))
 def legacy(self):
  # actual native APPLESEED 004 candidate enumeration, only public examples; no held-out supplied
  apple=self.group('apple');spec={'domain':[0,256],'examples':[[e['values'][0],e['expected']] for e in self.t['examples']]}
  out=self.native([sys.executable,'-c','import json,cultivate,sys;print(json.dumps(cultivate.candidates(json.loads(sys.argv[1]))))',canon(spec)],cwd=apple)
  self.cache['legacy_candidates']=out
  return out
 def check_sources(self,g):
  m=self.k.manifest();info=m['groups'][g]
  for f in info['files']:self.k.bytes_for(f)
  return info.get('commit',info.get('archive_sha256'))
 def probe(self,route):
  # This method is called only after the native MOTIF planner chooses the query.
  try:
   if route=='a_legacy':
    candidates=self.legacy()
    # travel needs signed reLATTE custody that native bare affine computation does not offer.
    ready=len(candidates)==1 and self.t['kind']!='travel'
    raw={'candidate_count':len(candidates),'native_candidates':candidates,'crossing_required':self.t['kind']=='travel','source':'APPLESEED 004 exact ancestor'}
   elif route in ('b_native','b_travel'):
    codes=[self.check_sources('stem')]
    if route=='b_travel':codes.extend([self.check_sources('relatte'),self.check_sources('jcs')])
    ready=self.runtime and bool(shutil.which('cc')) and (route!='b_travel' or bool(shutil.which('node')))
    raw={'exact_source':codes,'runtime_available':ready,'declared_runtime_enabled':self.runtime}
   elif route=='a_local':
    if self.local is None or not self.local.exists():ready=False;raw={'reason':'LOCAL_SOURCE_ABSENT'}
    else:
     self.k.verify_group('human',self.local);ready=bool(shutil.which('node'));raw={'source':'exact already-local native source','runtime_available':ready}
   elif route=='b_recover':
    pin=self.check_sources('human');ready=bool(shutil.which('node'));raw={'source_commit':pin,'runtime_available':ready}
   else:raise ValueError('unknown route')
   return {'schema':'carpkey.locksmith-probe/v1','route':route,'observed_ready':bool(ready),'details':raw,'authority':'none'}
  except (ValueError,OSError,KeyError) as e:
   return {'schema':'carpkey.locksmith-probe/v1','route':route,'observed_ready':False,'details':{'reason':str(e)[:200]},'authority':'none'}
 def attempt(self,route):
  t=self.t;k=self.k
  try:
   if route=='a_legacy':
    apple=self.group('apple');r=self.cache['legacy_candidates'][0]
    # independent expected results in held-out case data; native evaluator does not see the expected values.
    seen=[]
    for ex in t['challenges']:
     y=self.native([sys.executable,'-c','import json,cultivate,sys;print(json.dumps(cultivate.compute(json.loads(sys.argv[1]),int(sys.argv[2]))))',canon(r),ex['values'][0]],cwd=apple)
     seen.append({'input':ex['values'][0],'actual':y,'expected':ex['expected'],'correct':y==ex['expected']})
    success=all(x['correct'] for x in seen);raw={'legacy_recipe':r,'held_out':seen,'artifact':'native bounded evaluation'}
   elif route in ('b_native','b_travel'):
    stem=self.group('stem');dest=self.root/'native-carrier'
    if route=='b_travel':
     rel=self.group('relatte');dep=self.group('jcs');shutil.move(str(dep/'node_modules'),rel/'node_modules')
     parcel=k.parcel(t['program'],t['origin'],t['recipient'],t['examples']);p=self.root/'parcel.json';k.write(p,parcel);env=self.root/'envelope.json'
     seal=k.node('bridge.mjs','seal',rel,p,env,t['origin'],t['recipient'])
     receiver=self.root/'receiver';custody=k.node('bridge.mjs','receive',rel,receiver,p,env,t['recipient'])
     retained=receiver/'payloads'/(custody['crossing']+'.bin');need(retained.read_bytes()==p.read_bytes() and custody['admitted']==[],'custody discrepancy')
     p.unlink();env.unlink()
     native=k.accept(stem,retained,t['recipient'],t['challenges'],dest,True)
     cold=k.node('bridge.mjs','cold',rel,receiver,custody['crossing'])
     raw={'custody':custody,'cold':cold,'native':native['native']}
    else:raw={'native':k.compile_program(stem,t['program'],t['examples']+t['challenges'],dest,True)}
    seen=[]
    for ex in t['challenges']:
     y=int(k.run([dest/'tool',ex['values'][0]]).strip());seen.append({'input':ex['values'][0],'actual':y,'expected':ex['expected'],'correct':y==ex['expected']})
    success=all(x['correct'] for x in seen);raw.update({'held_out':seen,'artifact_sha256':k.sha((dest/'tool').read_bytes())})
   elif route in ('a_local','b_recover'):
    path=self.local if route=='a_local' else self.group('human')
    # Re-check immediately before execution; no mutation of the supplied source.
    k.verify_group('human',path)
    observed=k.node('bridge.mjs','lexicon',path)
    success=observed['result']['duplicates']==[['first.txt','second.txt']] and observed['negative']=='destructive intent stays clarify'
    raw={'native_report':observed,'fixture_expected':['first.txt','second.txt']}
   else:raise ValueError('unknown route')
   return {'schema':'carpkey.locksmith-attempt/v1','route':route,'verified':bool(success),'details':raw,'authority':'none','scope':'bounded local fixture'}
  except (ValueError,OSError,KeyError,TypeError) as e:return {'schema':'carpkey.locksmith-attempt/v1','route':route,'verified':False,'details':{'reason':str(e)[:400]},'authority':'none','scope':'bounded local fixture'}
def solve(task,memory,*,learn=False,influence=True,confirm=False,budget=2,local=None,runtime=True,artifacts=None):
 t=validate(task);need(type(budget)==int and 1<=budget<=5,'probe budget')
 if artifacts is not None:need(not Path(artifacts).exists() and Path(artifacts).parent.is_dir(),'fresh artifact destination required')
 base={'schema':'carpkey.locksmith-result/v1','task':t['id'],'family':family(t),'task_sha256':sha(t),'memory_enabled':influence,'learn':learn,'authority':'none','steps':[],'actual_probe_count':0,'actual_attempt_count':0,'keys_recruited':[]}
 # Permission is prior to any local effect. Do not record permission denial as capability failure.
 if not confirm:return {**base,'status':'HOLD_LOCAL_CONFIRMATION_REQUIRED','next':'Select this bounded local rehearsal explicitly.'}
 with environment() as (root,k,motif):
  cap=k.find(t['capability']);base['discovery']=cap;base['keys_recruited'].append('DISCOVER')
  if t['kind']=='unknown' or cap.get('candidate') is None:
   return {**base,'status':'HOLD_DISCOVERY_INCOMPLETE','next':'Search additional exact source, not invent absence.'}
  routes=ROUTES[t['kind']];prior={r:memory.pressure(t,r,influence) for r in routes};base['influence_trace']=prior
  # Native MOTIF models only direct probes. Each sensor is an actual implemented capability preflight.
  # Rewards are preference weights, not truth. One-probe horizon, stop when a verified route succeeds.
  inst=motif.Instrument(routes,direct_cost=1,pair_cost=2,can_pair=False,source_ref='carpkey:fixed-local-preflight/v1')
  caps=tuple(motif.Capability(r,(motif.Literal(r,1),),prior[r]['weight']) for r in routes)
  task_model=motif.Task(t['id'],inst,caps,budget);planner=motif.Planner(task_model);belief=planner.root
  adapters=Adapters(root,k,t,local,runtime)
  remaining=budget
  while remaining:
   pick=planner.choose(belief,1,'DIRECT_OPTIMAL');query=pick['query']
   if query is None:break
   need(motif.verify_instrument(task_model,query) and query.kind=='DIRECT','unsupported question')
   route=query.tests[0].variable
   start=time.monotonic_ns();p=adapters.probe(route);elapsed=time.monotonic_ns()-start
   need(type(p['observed_ready']) is bool,'invalid probe result')
   before=len(belief);belief=dict(planner.branches(belief,query))[int(p['observed_ready'])]
   remaining-=1;base['actual_probe_count']+=1
   e=memory.record(t,route,'probe','ready' if p['observed_ready'] else 'not_ready',p,learn)
   row={'selected_query':query.key,'selection_proposals':pick['proposals'],'belief_before':before,'belief_after':len(belief),'probe':p,'elapsed_ns':elapsed,'memory_event':e}
   base['steps'].append(row)
   if not p['observed_ready']:continue
   base['actual_attempt_count']+=1
   start=time.monotonic_ns();a=adapters.attempt(route);row['attempt_elapsed_ns']=time.monotonic_ns()-start;row['attempt']=a
   a['keys_exercised']=KEYS[route]
   row['attempt_memory_event']=memory.record(t,route,'attempt','verified' if a['verified'] else 'refused',a,learn)
   if a['verified']:
    base['keys_recruited']+=KEYS[route]
    if artifacts is not None:
     # Explicit local output, no existing paths overwritten. Native carrier is not auto-installed.
     d=Path(artifacts);d.mkdir(exist_ok=False)
     try:
      if route in ('b_native','b_travel'):
       shutil.copytree(root/'native-carrier',d/'carrier')
       need(digest_file(d/'carrier/tool')==a['details']['artifact_sha256'],'retained artifact digest mismatch')
      elif route=='b_recover':shutil.copytree(adapters.group('human'),d/'instrument')
      elif route=='a_local':k.recover('human',d/'instrument')
      save(d/'verified-result.json',a);base['artifact_retained']=True
     except Exception as e:
      (d/'INCOMPLETE').write_text(str(e)[:400]);base['artifact_retained']=False;base['retention_error']=str(e)[:400]
    else:base['artifact_retained']=False
    return {**base,'status':'VERIFIED_BOUNDED_RESULT','route':route,'next':'Independent quest witness may review; no automatic acceptance.'}
  return {**base,'status':'HOLD_NO_VERIFIED_ROUTE','next':'Keep the failed probes and attempts; new evidence or a larger permitted action set is needed.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
 sub.add_parser('verify')
 s=sub.add_parser('run');s.add_argument('task',type=Path);s.add_argument('output',type=Path);s.add_argument('--memory',type=Path,default=Path('locksmith-memory.sqlite'));s.add_argument('--learn',action='store_true');s.add_argument('--no-influence',action='store_true');s.add_argument('--confirm',action='store_true');s.add_argument('--budget',type=int,default=2);s.add_argument('--local-source',type=Path);s.add_argument('--runtime-unavailable',action='store_true');s.add_argument('--artifacts',type=Path)
 s=sub.add_parser('memory');s.add_argument('path',type=Path)
 n=p.parse_args()
 if n.command=='verify':
  m=verify_sources();print(json.dumps({'source_groups':len(m['native']),'ancestor_sha256':m['ancestor_sha256'],'verified':True}));return
 if n.command=='memory':
  memory=Memory(n.path,readonly=True);rows,head=memory.replay();print(json.dumps({'events':len(rows),'head':head,'evidence':rows},indent=2));memory.close();return
 need(not n.output.exists(),'fresh output required')
 m=Memory(n.memory,readonly=not (n.learn and n.confirm))
 try:r=solve(load(n.task),m,learn=n.learn and n.confirm,influence=not n.no_influence,confirm=n.confirm,budget=n.budget,local=n.local_source,runtime=not n.runtime_unavailable,artifacts=n.artifacts)
 finally:m.close()
 save(n.output,r);print(json.dumps({k:r[k] for k in ('task','status','keys_recruited','actual_probe_count','actual_attempt_count','next')},indent=2))
if __name__=='__main__':
 try:main()
 except (ValueError,OSError,KeyError,TypeError,sqlite3.Error,subprocess.TimeoutExpired) as e:print('HOLD:',e,file=sys.stderr);sys.exit(2)
