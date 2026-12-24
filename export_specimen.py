"""Make the specimen self-contained so it can be opened from disk."""
import base64
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def read(relative):
    return (ROOT/relative).read_text(encoding='utf-8')


def data(path):
    return base64.b64encode(path.read_bytes()).decode('ascii')


def script_json(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')


def export():
    report=json.loads(read('demo/report.json'))
    browser_path=ROOT/'demo/browser.json'
    browser=json.loads(browser_path.read_text(encoding='utf-8')) if browser_path.exists() else None
    current={f['file']:f['sha256'] for f in report['files'] if f['file'].endswith('.woff2')}
    if browser and not all(len(row)>=4 and current.get(row[0])==row[3] for row in browser['files']):
        browser=None
    font_files=sorted(path for directory in ['fonts/webfonts','fonts/ui','demo/reference']
                      for path in (ROOT/directory).glob('*.woff2'))
    assets={path.name:data(path) for path in font_files}
    state={'report':report,'features':json.loads(read('demo/features.json')),'browser':browser}
    css=read('velioo.css')+'\n'+read('velioo-ui.css')
    script=rf'''
const fontData={script_json(assets)};
const urls=Object.fromEntries(Object.entries(fontData).map(([name, encoded])=>[
  name, URL.createObjectURL(new Blob([Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))],{{type:"font/woff2"}}))
]));
window.veliooOffline={{...{script_json(state)},urls}};
const inlineFonts=document.createElement("style");
inlineFonts.textContent={script_json(css)}.replace(/\.\/fonts\/(?:webfonts|ui)\/([\w.-]+\.woff2)/g, (_,name)=>urls[name]);
document.head.append(inlineFonts);
'''
    html=read('demo/index.html')
    html=re.sub(r'<link rel="stylesheet" href="[^"]+">','',html)
    html=html.replace('</head>','<style>\n'+read('demo/style.css')+'\n</style>\n</head>')
    html=html.replace('class="wordmark" href="/"','class="wordmark" href="#"')
    html=re.sub(r'<a href="/download"[^>]*>.*?</a>','',html)
    html=html.replace('src="/demo/pilot.png"','src="data:image/png;base64,'+data(ROOT/'demo/pilot.png')+'"')
    html=html.replace('href="/OFL.txt"','download="OFL.txt" href="data:text/plain;base64,'+data(ROOT/'OFL.txt')+'"')
    html=html.replace('<script type="module" src="/demo/app.js"></script>',
                      '<script>\n'+script+'</script>\n<script type="module">\n'+read('demo/app.js')+'\n</script>')
    output=ROOT/'Velioo.html'
    output.write_text(html,encoding='utf-8',newline='\n')
    return output


if __name__=='__main__':
    print(export())
