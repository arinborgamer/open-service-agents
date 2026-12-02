"""Loopback-only public-site preview. Its fixed allowlist cannot serve private Studio files."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote,urlsplit

ROOT=Path(__file__).resolve().parents[1]/'public-site'
ASSETS=('site.css','studio-polish.css','filament-field.js','brand-hero.js','interactions.css','interactions.js','motion-math.js','burn-portal.js','ascii-field.js','editorial-motion.js','editorial-motion.css','assets/paper-grain.svg','assets/mark.svg','assets/fonts/Manrope-Regular.ttf','assets/fonts/Manrope-Bold.ttf',
        'assets/fonts/SourceSerif4-Regular.ttf','assets/fonts/Manrope-OFL.txt','assets/fonts/SourceSerif4-OFL.txt')
ROUTES={'/':'index.html',**{'/'+name:name for name in ASSETS},**{'/'+name:name+'.html' for name in ('about','contact','business','terms','privacy','refunds')}}
TYPES={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8',
       '.svg':'image/svg+xml','.ttf':'font/ttf','.txt':'text/plain; charset=utf-8'}


def make_server(root=ROOT,port=8790):
    root=Path(root).resolve()
    class Handler(BaseHTTPRequestHandler):
        server_version='sW1TEPreview'
        def log_message(self,*args):pass
        def allowed_host(self):
            values=self.headers.get_all('Host',[])
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            return len(values)==1 and values[0].strip().lower() in allowed
        def send(self,status,body=b'',mime='text/plain; charset=utf-8'):
            self.send_response(status)
            headers={'Content-Type':mime,'Content-Length':str(len(body)),'Cache-Control':'no-store',
                'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer',
                'Permissions-Policy':'camera=(), microphone=(), geolocation=(), payment=()',
                'Cross-Origin-Opener-Policy':'same-origin',
                'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-src 'none'; object-src 'none'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"}
            for key,value in headers.items():self.send_header(key,value)
            if status==405:self.send_header('Allow','GET, HEAD')
            self.end_headers()
            if self.command!='HEAD':self.wfile.write(body)
        def do_GET(self):
            if not self.allowed_host():return self.send(403,b'Local preview host required.')
            try:
                path=unquote(urlsplit(self.path).path)
                name=ROUTES.get(path)
                if name is None:return self.send(404,b'Not found.')
                target=(root/name).resolve()
                if not target.is_relative_to(root) or not target.is_file():return self.send(404,b'Not found.')
                return self.send(200,target.read_bytes(),TYPES[target.suffix])
            except (OSError,ValueError):return self.send(404,b'Not found.')
        def do_HEAD(self):self.do_GET()
        def do_POST(self):
            if not self.allowed_host():return self.send(403,b'Local preview host required.')
            self.send(405,b'This preview accepts no submissions.')
        do_PUT=do_POST
        do_DELETE=do_POST
        do_PATCH=do_POST
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler);server.daemon_threads=True
    return server


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',type=int,default=8790);args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error('Choose a local port from1024 to65535.')
    server=make_server(port=args.port)
    print(f'Local website: http://127.0.0.1:{args.port} — not published.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
