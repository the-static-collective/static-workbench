#!/usr/bin/env python3
"""CARPKEY: local, source-addressed, bounded instrument recovery. No arbitrary parcel code."""
import argparse, hashlib, importlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ANCHOR='18a982e349bc62c49233cfe76c7897446bc13cb450a56cf830919cf513574fc9'
MAX=65536
def need(test,reason):
 if not test: raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def load(p,limit=MAX):
 p=Path(p);need(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,'missing, unsafe or oversized input')
 def pairs(xs):
  out={}
  for k,v in xs:need(k not in out,'duplicate key');out[k]=v
  return out
 return json.loads(p.read_bytes(),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('nonfinite')))
def write(p,v):
 with Path(p).open('x',encoding='utf8') as f:f.write(canonical(v)+'\n')
def manifest():
 raw=(ROOT/'MANIFEST.json').read_bytes();need(sha(raw)==ANCHOR,'manifest anchor mismatch')
 return json.loads(raw)
def bytes_for(f):
 s=f['sha256'];need(re.fullmatch('[0-9a-f]{64}',s) is not None,'invalid object address')
 p=ROOT/'objects'/s;need(p.is_file() and not p.is_symlink(),'missing object '+s)
 b=p.read_bytes();need(len(b)==f['bytes'] and sha(b)==s,'object mismatch '+s)
 if 'git_blob' in f:need(blob(b)==f['git_blob'],'Git blob mismatch')
 return b
def safe(p):
 return isinstance(p,str) and re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',p) and not any(x in ('.','..') for x in p.split('/'))
def recover(group,dest):
 info=manifest()['groups'].get(group);need(info is not None,'unknown group')
 d=Path(dest).absolute();need(not d.exists() and d.parent.is_dir(),'fresh destination required')
 files=info['files'];need(len({f['path'] for f in files})==len(files) and all(safe(f['path']) for f in files),'unsafe manifest')
 # Validate every object before creating a destination; no arbitrary source supplied by caller.
 verified=[(f,bytes_for(f)) for f in files]
 with tempfile.TemporaryDirectory(prefix='stage-',dir=d.parent) as tmp:
  s=Path(tmp)/'payload';s.mkdir()
  for f,b in verified:
   p=s/f['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
  need(not d.exists(),'destination appeared')
  s.rename(d)
 return {'group':group,'identity_verified':True,'files':len(files),'source':info.get('commit',info.get('archive_sha256',info.get('package'))),'authority':'none'}
def verify():
 m=manifest()
 for name in ('atlas','radar'):need(sha((ROOT/(name+'.json')).read_bytes())==m[name+'_sha256'],'observation mismatch')
 for g in m['groups'].values():
  for f in g['files']:bytes_for(f)
 return {'groups':len(m['groups']),'files':sum(len(g['files']) for g in m['groups'].values()),'anchor':ANCHOR,'authority':'none'}
# Use original source-owned descriptors when present; other entries are explicit local declarations.
DECLS={'stem.compose':('stem','scripts/carpstem-differentiate.py'),'graft.visual':('graft','src/visual-grammar-030.mjs'),'relatte.custody':('relatte','src/receiver.ts'),'relatte.deep-glean':('relatte','experiments/lantern-commons-014/provider_inventory_026.mjs'),'cannon.verify':('cannon','experiments/cannon-094/verify.mjs')}
def run(args,**kw):
 p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=60,**kw)
 need(p.returncode==0,('native HOLD: '+p.stderr.strip()+' '+p.stdout.strip())[:2000]);return p.stdout
def node(script, *args, cwd=None):return json.loads(run(['node',ROOT/script,*args],cwd=cwd))
def find(goal):
 m=manifest();atlas=load(ROOT/'atlas.json',2_000_000);radar=load(ROOT/'radar.json',200_000)
 need(sha((ROOT/'atlas.json').read_bytes())==m['atlas_sha256'] and sha((ROOT/'radar.json').read_bytes())==m['radar_sha256'],'observation mismatch')
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)/'cap';recover('capillary',d)
  sys.path.insert(0,str(d))
  try:
   from static_workbench.capillary_teachme import lookup_atlas
   from static_workbench.capillary import select_capability
   from static_workbench.capillary_gap import route_gap
   if goal in DECLS:
    group,path=DECLS[goal];g=m['groups'][group];decl={'schema':'capillary.declarations/1','capabilities':[{'id':goal,'repo':g['repository'],'branch':g['branch'],'commit':g['commit']}]}
    r=select_capability(goal,radar,decl)
    if r['candidate']:
     f=next(f for f in g['files'] if f['path']==path);r.update({'source_path':path,'source_blob':f['git_blob'],'portable_group':group})
    return r
   r=lookup_atlas(goal,radar,atlas)
   if r['candidate']:
    c=r['candidate'];group=next(k for k,v in m['groups'].items() if v.get('commit')==c['commit'])
    f=next((f for f in m['groups'][group]['files'] if f['path']==c['source']),None)
    if f is None:r['portable_status']='HOLD_SOURCE_NOT_CARRIED'
    else:
     need(f['git_blob']==c['source_blob'],'atlas blob mismatch');r['portable_group']=group
   else:r['gap_route']=route_gap(goal,radar,atlas)['status']
   return r
  finally:
   sys.path.remove(str(d))
   for mod in list(sys.modules):
    if mod=='static_workbench' or mod.startswith('static_workbench.'):del sys.modules[mod]
def compile_program(stem,program,examples,dest,confirm):
 need(confirm,'explicit local compile confirmation required')
 stem=Path(stem);dest=Path(dest);need(not dest.exists(),'fresh carrier')
 # Never execute a changed runner, organ, or LOADOUT; caller cannot import code.
 verify_group('stem',stem,exclude_docs=True)
 with tempfile.TemporaryDirectory() as tmp:
  req=Path(tmp)/'program.json';write(req,{'program':program,'examples':examples})
  tool=stem/'scripts/carpstem-differentiate.py';anchor=sha((stem/'carpstem/tissue/manifest.json').read_bytes())
  result=json.loads(run([sys.executable,tool,stem/'carpstem/tissue',anchor,req,dest,*sum([['--allow-effect',x] for x in ['LOCAL_READ','LOCAL_COMPUTE','CREATE_LOCAL_ARTIFACT','COMPILE_SEED']],[])]))
  return result
def verify_group(group,root,exclude_docs=False):
 for f in manifest()['groups'][group]['files']:
  if exclude_docs and f['path'].startswith('docs/'):continue
  p=Path(root)/f['path'];need(p.is_file() and not p.is_symlink() and sha(p.read_bytes())==f['sha256'],'restored file mismatch '+f['path'])
def parcel(program,origin,recipient,examples):
 # only typed program data, no arbitrary source, authority or commands
 need(re.fullmatch('[0-9a-f]{32}',origin) and re.fullmatch('[0-9a-f]{32}',recipient) and origin!=recipient,'independent world IDs required')
 body={'schema':'carpkey.program-parcel/v1','origin':origin,'recipient':recipient,'program':program,'examples':examples,'shelf_anchor':ANCHOR,'authority':'none'}
 return {'id':sha(canonical(body).encode()),'body':body}
def read_parcel(v,recipient):
 need(type(v)==dict and set(v)=={'id','body'},'parcel shape');b=v['body']
 need(type(b)==dict and set(b)=={'schema','origin','recipient','program','examples','shelf_anchor','authority'},'body fields')
 need(b['schema']=='carpkey.program-parcel/v1' and b['shelf_anchor']==ANCHOR and b['authority']=='none' and b['recipient']==recipient,'parcel destination or anchor mismatch')
 need(parcel(b['program'],b['origin'],b['recipient'],b['examples'])==v,'parcel digest mismatch')
 need(type(b['examples'])==list and 2<=len(b['examples'])<=16,'example bound')
 for ex in b['examples']:need(type(ex)==dict and set(ex)=={'values','expected'} and type(ex['values'])==list and type(ex['expected']) in (int,bool),'example shape')
 return b
def accept(stem,parcel_path,recipient,challenge,dest,confirm):
 need(confirm,'explicit recipient acceptance required')
 v=load(parcel_path);b=read_parcel(v,recipient)
 need(type(challenge)==list and 2<=len(challenge)<=16,'independent challenge required')
 seen={canonical(e['values']) for e in b['examples']}
 need(all(canonical(e['values']) not in seen for e in challenge) and len({canonical(e['values']) for e in challenge})==len(challenge),'challenge must be unseen')
 # Native CarpStem checks typed grammar, independent interpreter and actual emitted C against all cases.
 r=compile_program(stem,b['program'],b['examples']+challenge,dest,confirm)
 receipt={'schema':'carpkey.local-admission/v1','parcel':v['id'],'recipient':recipient,'challenge_count':len(challenge),'native':r,'authority':'local specimen only','automatic_install':False}
 write(Path(dest)/'carpkey-admission.json',receipt);return receipt
def main():
 p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='op',required=True)
 s.add_parser('verify');s.add_parser('list')
 a=s.add_parser('find');a.add_argument('capability')
 a=s.add_parser('recover');a.add_argument('group');a.add_argument('destination',type=Path)
 a=s.add_parser('make-parcel');a.add_argument('request',type=Path);a.add_argument('origin');a.add_argument('recipient');a.add_argument('output',type=Path)
 a=s.add_parser('transfer');a.add_argument('parcel',type=Path);a.add_argument('recipient');a.add_argument('receiver',type=Path)
 a=s.add_parser('cold');a.add_argument('receiver',type=Path);a.add_argument('crossing')
 a=s.add_parser('compile');a.add_argument('request',type=Path);a.add_argument('destination',type=Path);a.add_argument('--confirm',action='store_true')
 a=s.add_parser('accept');a.add_argument('parcel',type=Path);a.add_argument('recipient');a.add_argument('challenge',type=Path);a.add_argument('destination',type=Path);a.add_argument('--confirm',action='store_true')
 n=p.parse_args()
 if n.op=='list':r={'source_owned':['teachme.discover','human-terminal.infer','human-terminal.local-files','readme.demo'],'local_declarations':DECLS,'groups':list(manifest()['groups']),'authority':'none'}
 elif n.op=='verify':r=verify()
 elif n.op=='find':r=find(n.capability)
 elif n.op=='recover':r=recover(n.group,n.destination)
 elif n.op=='make-parcel':
  req=load(n.request);need(set(req)=={'program','examples'},'request fields')
  v=parcel(req['program'],n.origin,n.recipient,req['examples']);read_parcel(v,n.recipient)
  # Native grammar checks the program before it becomes a carried proposal.
  with tempfile.TemporaryDirectory() as tmp:
   stem=Path(tmp)/'stem';recover('stem',stem);run([sys.executable,stem/'carpstem/tissue/grammar.py'],input=canonical(req['program']))
  write(n.output,v);r={'id':v['id'],'recipient':n.recipient,'authority':'none','state':'proposal'}
 elif n.op in ('transfer','cold'):
  with tempfile.TemporaryDirectory() as tmp:
   rel=Path(tmp)/'rel';dep=Path(tmp)/'dep';recover('relatte',rel);recover('jcs',dep);shutil.move(str(dep/'node_modules'),rel/'node_modules');verify_group('jcs',rel)
   if n.op=='transfer':
    b=read_parcel(load(n.parcel),n.recipient);env=Path(tmp)/'crossing.json';node('bridge.mjs','seal',rel,n.parcel,env,b['origin'],n.recipient)
    r=node('bridge.mjs','receive',rel,n.receiver,n.parcel,env,n.recipient)
   else:
    need(re.fullmatch('relatte-crossing-v0:[0-9a-f]{64}',n.crossing) is not None,'invalid crossing')
    r=node('bridge.mjs','cold',rel,n.receiver,n.crossing)
 else:
  with tempfile.TemporaryDirectory() as tmp:
   stem=Path(tmp)/'stem';recover('stem',stem)
   if n.op=='compile':
    request=load(n.request);need(set(request)=={'program','examples'},'request fields')
    r=compile_program(stem,request['program'],request['examples'],n.destination,n.confirm)
   else:r=accept(stem,n.parcel,n.recipient,load(n.challenge),n.destination,n.confirm)
 print(json.dumps(r,indent=2))
if __name__=='__main__':
 try:main()
 except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as e:print('HOLD:',e,file=sys.stderr);sys.exit(2)
