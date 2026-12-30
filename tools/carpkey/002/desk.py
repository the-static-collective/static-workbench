"""Local-only, fixed fictional specimen desk. No arbitrary commands, imports or personal file selection."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import argparse,html,json,secrets,threading,time,urllib.parse,webbrowser
from pathlib import Path
import locksmith as l
E=l.ROOT/'examples'
TASKS={'clamp-training':'1 · Train on an old blocked clamp','clamp-next':'2 · Try a different clamp','affine':'3 · Try an unrelated ordinary recipe','missing-source':'4 · Recover a missing archive tool','travel':'5 · Carry a new instrument'}
class Desk(ThreadingHTTPServer):
 def __init__(self,path,port):
  self.path=Path(path).resolve();self.path.mkdir(parents=True,exist_ok=True)
  self.token=secrets.token_urlsafe(32);self.lock=threading.Lock();self.last=None
  super().__init__(('127.0.0.1',port),Handler)
class Handler(BaseHTTPRequestHandler):
 def respond(self,body,status=200):
  b=body.encode();self.send_response(status);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path!='/':return self.respond('Not found',404)
  m=l.Memory(self.server.path/'experience.sqlite',readonly=True)
  try:rows,head=m.replay()
  except Exception:return self.respond('Local memory integrity HOLD. No action.',500)
  finally:m.close()
  options=''.join(f'<option value="{k}">{html.escape(v)}</option>' for k,v in TASKS.items())
  r=self.server.last
  if r:
   details='<h2>'+html.escape(r['status'])+'</h2><p>Readiness checks: '+str(r['actual_probe_count'])+' · tool attempts: '+str(r['actual_attempt_count'])+'</p><p>'+html.escape(' → '.join(r['keys_recruited']))+'</p>'
   for q in r['steps']:
    details+='<p><strong>'+html.escape(q['selected_query'])+'</strong> · '+('ready' if q['probe']['observed_ready'] else 'not ready')+(' · verified' if q.get('attempt',{}).get('verified') else '')+'</p>'
   details+='<p>'+html.escape(r['next'])+'</p><details><summary>Actual receipt</summary><pre>'+html.escape(json.dumps(r,indent=2))+'</pre></details>'
  else:details='<p>No quest run yet. Choose a fictional specimen.</p>'
  self.respond(f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Locksmith</title><style>body{{max-width:760px;margin:24px auto;padding:16px;color:#e8eada;background:#101b20;font:17px/1.5 system-ui}}h1,h2{{color:#f6d897}}form,section{{border:1px solid #54766b;background:#1c2e30;padding:18px;border-radius:13px}}button,select{{max-width:100%;font:inherit;padding:10px;margin:5px 0;border-radius:5px}}button{{background:#e9cb84;color:#172327;border:0}}label{{display:block;margin:10px 0}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}}small{{color:#aed7c0}}</style><main><small>CARPKEY 002 · LOCAL WORKSHOP</small><h1>🔑 The Locksmith Loop</h1><p>Give the keyring a stuck fictional quest. It chooses a probe, tests the route and remembers only if you say so.</p><form method="post" action="/run"><input type="hidden" name="token" value="{self.server.token}"><label>Quest<select name="task">{options}</select></label><label><input type="checkbox" name="learn" value="1"> Keep this tested experience locally</label><label><input type="checkbox" name="cold" value="1"> Ignore previous experience for this trial (comparison)</label><button>Run bounded local quest</button></form><p>Memory: {len(rows)} evidence events · No network, real-world action or automatic review approval.</p><section>{details}</section></main></html>''')
 def do_POST(self):
  if self.path!='/run' or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.respond('Not allowed',403)
  try:
   n=int(self.headers.get('Content-Length','0'));l.need(0<n<=4096,'request size')
   form=urllib.parse.parse_qs(self.rfile.read(n).decode(),max_num_fields=4)
   l.need(form.get('token')==[self.server.token] and form.get('task',[None])[0] in TASKS,'bad form')
   if not self.server.lock.acquire(blocking=False):return self.respond('Quest already running; try again.',409)
   try:
    key=form['task'][0];learn=form.get('learn')==['1'];cold=form.get('cold')==['1']
    m=l.Memory(self.server.path/'experience.sqlite',readonly=not learn)
    label=time.time_ns();dest=self.server.path/f'artifact-{label}'
    try:r=l.solve(l.load(E/(key+'.json')),m,confirm=True,learn=learn,influence=not cold,artifacts=dest)
    finally:m.close()
    l.save(self.server.path/f'receipt-{label}.json',r);self.server.last=r
   finally:self.server.lock.release()
   self.send_response(303);self.send_header('Location','/');self.end_headers()
  except (ValueError,OSError,KeyError,TypeError) as e:return self.respond('HOLD: '+html.escape(str(e)),400)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workdir',type=Path,default=Path('locksmith-local'));p.add_argument('--port',type=int,default=8095);a=p.parse_args()
 l.verify_sources();server=Desk(a.workdir,a.port);print(f'Open http://127.0.0.1:{server.server_port} (local fixed fixtures; Ctrl+C closes)',flush=True)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close()
if __name__=='__main__':main()
