"""Read local Git objects. Never check out, fetch, invoke a diff driver or run project code."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import documents

class LocalGit:
    def __init__(self,path):
        git=shutil.which('git')
        if not git:
            raise ValueError('Install Git for the local repository reader.')
        if not ((path/'.git').exists() or ((path/'HEAD').is_file() and (path/'objects').is_dir())):
            raise ValueError('Choose the repository root or a bare mirror.')
        env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_NO_LAZY_FETCH='1',
                   GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='',GIT_OPTIONAL_LOCKS='0')
        self.opts=dict(cwd=path,env=env,stderr=subprocess.PIPE)
        self.cmd=[git,'--no-pager','--no-replace-objects','-c','core.hooksPath='+os.devnull,
                  '-c','core.fsmonitor=false','-c','log.showSignature=false']

    def read(self,*args):
        p=subprocess.run(self.cmd+list(args),**self.opts,stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE,timeout=120)
        if p.returncode:
            raise ValueError('Git read failed. Check repository completeness and permissions.')
        return p.stdout

    def heads(self):
        refs=self.read('for-each-ref','--format=%(objectname) %(refname) %(symref)','refs/heads','refs/remotes')
        return {ref:oid for oid,ref,sym in (line.split(' ',2) for line in refs.decode().splitlines()) if not sym}

    def tree(self,oid,skips):
        for entry in self.read('ls-tree','-r','-l','-z',oid).split(b'\0'):
            if not entry:
                continue
            meta,path=entry.split(b'\t',1)
            mode,kind,blob,size=meta.split()
            try:
                name=path.decode()
            except UnicodeDecodeError:
                skips['non_utf8_path']+=1
                continue
            if mode not in (b'100644',b'100755') or not documents.allowed(name):
                skips['excluded']+=1
                continue
            if int(size)>documents.MAX:
                skips['oversize']+=1
                continue
            yield name,blob.decode()

    def history(self,heads,previous):
        # Feed revisions on stdin to handle large sets of refs. Only exclude objects still present.
        tips=set(heads.values())
        old=set(previous.values())
        if tips.issubset(old):
            return
        exclusions=[]
        if old:
            checked=subprocess.run(self.cmd+['cat-file','--batch-check=%(objecttype)'],**self.opts,
                                   input=('\n'.join(sorted(old))+'\n').encode(),stdout=subprocess.PIPE,
                                   check=True,timeout=60)
            exclusions=['^'+oid for oid,kind in zip(sorted(old),checked.stdout.splitlines()) if kind==b'commit']
        with tempfile.TemporaryFile() as spool:
            result=subprocess.run(self.cmd+['rev-list','--parents','--timestamp','--stdin'],**self.opts,
                                  input=('\n'.join(sorted(tips)+exclusions)+'\n').encode(),
                                  stdout=spool,timeout=300)
            if result.returncode:
                raise ValueError('Unable to enumerate local Git history.')
            spool.seek(0)
            for line in spool:
                ts,oid,*parents=line.decode().split()
                yield oid,parents,int(ts)

    def __enter__(self):
        self.proc=subprocess.Popen(self.cmd+['cat-file','--batch'],**self.opts,
                                   stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        return self

    def object(self,oid,expected):
        p=self.proc
        p.stdin.write(oid.encode()+b'\n')
        p.stdin.flush()
        header=p.stdout.readline().split()
        if len(header)!=3 or header[0].decode()!=oid or header[1].decode()!=expected:
            raise ValueError('Missing or unexpected local Git object.')
        size=int(header[2])
        if size>documents.MAX:
            raise ValueError('Git object exceeds the intake limit.')
        data=p.stdout.read(size)
        if len(data)!=size or p.stdout.read(1)!=b'\n':
            raise ValueError('Incomplete Git object.')
        return data

    def __exit__(self,typ,val,tb):
        p=self.proc
        if typ:
            p.kill()
        p.stdin.close()
        p.wait(timeout=15)
        p.stdout.close()
        p.stderr.close()
        if not typ and p.returncode:
            raise ValueError('Git object reader failed.')
