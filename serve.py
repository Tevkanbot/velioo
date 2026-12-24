"""Serve only the specimen files on IPv4 loopback."""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
import webbrowser
from urllib.request import urlopen
from threading import Lock

ROOT=Path(__file__).resolve().parent
archive_lock=Lock()
class Specimen(SimpleHTTPRequestHandler):
    def translate_path(self,path):
        url=unquote(urlsplit(path).path)
        mapped={'/':'demo/index.html','/download':'Velioo-RU.zip'}
        rel=mapped.get(url,url.removeprefix('/'))
        parts=PurePosixPath(rel).parts
        allowed=(rel in ('Velioo-RU.zip','velioo.css','velioo-ui.css','OFL.txt') or
                 (parts and parts[0]=='demo') or parts[:2] in {('fonts','webfonts'),('fonts','ui')})
        if not allowed or '..' in parts or '\\' in rel or ':' in rel:
            return str(ROOT/'_missing')
        target=ROOT.joinpath(*parts)
        if rel=='Velioo-RU.zip' and not target.exists():
            from package_release import package
            with archive_lock:
                if not target.exists():package()
        return str(target)
    def list_directory(self,path):
        self.send_error(404)
    def end_headers(self):
        self.send_header('Cache-Control','no-cache')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Specimen','Velioo-RU')
        super().end_headers()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8743)
    p.add_argument('--open',action='store_true')
    a=p.parse_args()
    url=f'http://localhost:{a.port}/'
    if a.open:
        try:
            with urlopen(url,timeout=.5) as r:
                if r.headers.get('X-Specimen')=='Velioo-RU':
                    webbrowser.open(url)
                    raise SystemExit(0)
        except OSError:pass
    try:
        server=ThreadingHTTPServer(('127.0.0.1',a.port),Specimen)
    except OSError:
        url=f'http://localhost:{a.port}/'
        if a.open:
            try:
                with urlopen(url,timeout=2) as r:
                    if r.headers.get('X-Specimen')=='Velioo-RU':
                        webbrowser.open(url)
                        raise SystemExit(0)
            except OSError:pass
        raise
    with server as http:
        url=f'http://localhost:{http.server_port}/'
        print(url,flush=True)
        if a.open:webbrowser.open(url)
        http.serve_forever()
