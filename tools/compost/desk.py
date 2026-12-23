"""Loopback-only desk. Archive text is returned as data and rendered with textContent."""
import json
import secrets
import os
import webbrowser
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import compost as c
from action_shelf import checked_lexicon

def serve(db,root):
    token=secrets.token_urlsafe(32)
    here=Path(__file__).parent
    assets={'/':('index.html','text/html'),'/desk.css':('desk.css','text/css'),'/desk.js':('desk.js','text/javascript')}
    assets['/action-shelf.js']=('action-shelf.js','text/javascript')
    # Serve the same bytes we checked. A stale or missing copy cannot offer actions.
    owner=checked_lexicon(here/'vendor'/'living-lexicon.js')
    class Handler(BaseHTTPRequestHandler):
        timeout=5
        def log_message(self,*a):
            pass
        def reply(self,data,mime='application/json',code=200):
            if mime=='application/json':
                data=json.dumps(data,allow_nan=False).encode()
            self.send_response(code)
            self.send_header('Content-Type',mime+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.headers.get('Host')!=host:
                return self.reply({},code=404)
            if self.path=='/local-living-lexicon.js':
                return self.reply(owner,'text/javascript') if owner is not None else self.reply({},code=404)
            if self.path not in assets:
                return self.reply({},code=404)
            name,mime=assets[self.path]
            self.reply((here/name).read_bytes(),mime)
        def do_POST(self):
            if (self.path!='/api' or self.headers.get('Host')!=host or self.headers.get('Origin')!=origin
                or not secrets.compare_digest(self.headers.get('X-Key',''),token)):
                return self.reply({},code=403)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<64000:
                    raise ValueError('Request too large')
                a=json.loads(self.rfile.read(size))
                op=a.pop('op')
                if op=='stats':
                    value=c.stats(db)
                elif op=='feeds':
                    value=c.intake.feeds(db)
                elif op=='changes':
                    value=c.intake.changes(db,**a)
                elif op=='lineage':
                    value=c.intake.lineage(db,**a)
                elif op=='history':
                    value=c.intake.history(db,**a)
                elif op in ('seed_preview','seed_create'):
                    if set(a)-{'occ','needs','since','expected'}:
                        raise ValueError('Unexpected seed options.')
                    preview=op=='seed_preview'
                    if not preview and not a.get('expected'):
                        raise ValueError('Preview this experiment before creating it.')
                    value=c.seed_factory.build(db,root,preview=preview,
                        native=os.environ.get('COMPOST_MOTIF')=='1',**a)
                elif op=='germinate':
                    value=c.germination.scan(db,**a)
                elif op=='archaeology':
                    value=c.archaeology.trace(db,**a)
                elif op=='search':
                    value=c.search(db,**a)
                elif op=='dig':
                    value=c.digestion.discover(db,**a)
                elif op=='trail':
                    value=c.digestion.trail(db,**a)
                elif op=='motif':
                    value=c.digestion.motif_case(db,**a)
                elif op=='detail':
                    value=c.detail(db,**a,visit=True)
                elif op=='ask':
                    value=c.circulation.ask(db,**a)
                elif op=='record':
                    value=c.circulation.record(db,a)
                elif op=='returns':
                    value=c.circulation.returns(db,**a)
                elif op=='weave':
                    value=c.pollination.weave(db,**a)
                elif op=='pair':
                    value=c.pollination.pairing(db,**a)
                elif op=='related':
                    value=c.pollen(db,**a)
                elif op=='save':
                    value=c.save(db,**a)
                elif op=='export':
                    value=c.export(db,root)
                else:
                    raise ValueError('Unknown action')
                self.reply(value)
            except (ConnectionResetError,BrokenPipeError):
                return
            except Exception as e:
                db.rollback()
                self.reply({'error':str(e)},code=400)
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        host=f'127.0.0.1:{server.server_port}'
        origin='http://'+host
        url=origin+'/#'+token
        print('Private desk. Leave this window open. Ctrl+C to stop.\n'+url,flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
