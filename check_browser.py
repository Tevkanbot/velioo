"""Exercise the actual local WOFF2 specimen in Edge via Playwright and CDP."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from PIL import Image, ImageChops
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
def changed(first,second):
    a=Image.open(io.BytesIO(first)).convert('RGB');b=Image.open(io.BytesIO(second)).convert('RGB')
    return a.size==b.size and ImageChops.difference(a,b).getbbox() is not None

def run(url,channel):
    report=json.loads((ROOT/'demo/report.json').read_text(encoding='utf8'))
    files=[f for f in report['files'] if f['file'].endswith('.woff2')]
    allchars=''.join(chr(cp) for cp in report['coverage'])
    failures=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=channel,headless=True)
        p=browser.new_page(viewport={'width':1440,'height':990},device_scale_factor=1)
        p.on('pageerror',lambda e:failures.append(str(e)))
        responses={}
        def record_font(response):
            if response.url.endswith('.woff2') and response.request.resource_type=='font':
                responses[response.url]=response
        p.on('response',record_font)
        p.goto(url,wait_until='networkidle');p.wait_for_selector('#load:text("Загружен")')
        cdp=p.context.new_cdp_session(p);cdp.send('DOM.enable');cdp.send('CSS.enable')
        doc=cdp.send('DOM.getDocument')['root']['nodeId']
        def fonts(selector):
            node=cdp.send('DOM.querySelector',{'nodeId':doc,'selector':selector})['nodeId']
            return cdp.send('CSS.getPlatformFontsForNode',{'nodeId':node})['fonts']
        def check_fonts(selector,expected):
            active=[i for i in fonts(selector) if i['glyphCount']]
            assert active and all(i['isCustomFont'] and expected in i['familyName'] for i in active),(selector,active)
            return active
        def tab(page):p.locator('[data-page="'+page+'"]').click()
        def ready():
            p.wait_for_function("document.getElementById('load').textContent==='Загружен'")
            p.evaluate('document.fonts.ready')
        def select(f):
            typ='static' if not f['axes'] else 'full' if len(f['axes'])==3 else 'friendly'
            p.select_option('#family',typ)
            if typ=='static':p.select_option('#style',f['file'])
            ready()
            assert p.locator('#file').inner_text()==f['file']
            for axis in ['wght','ROND','opsz']:
                assert p.locator('#'+axis).is_visible()==any(a['tag']==axis for a in f['axes'])
        p.screenshot(path=ROOT/'proofs/demo-desktop.png')
        p.locator('#sample').fill('Проверка своих букв / Жфё')
        assert p.input_value('#sample')=='Проверка своих букв / Жфё'
        for key in ['Интерфейс','Абзац','Русский + латиница','Диакритика','Заголовок']:
            p.locator('#presets').get_by_role('button',name=key,exact=True).click()
            assert p.locator('#sample').input_value() and p.locator('#presets [aria-pressed=true]').inner_text()==key
        def slider(key,value):
            p.locator('#'+key).evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))}",str(value))
        p.locator('#auto').uncheck();assert p.locator('#opsz').is_enabled()
        for key,label,before,after in [('ROND','Скругление',0,100),('opsz','Оптический размер',9,32),('wght','Насыщенность',100,900)]:
            images=[]
            for value in [before,after]:
                p.get_by_role('button',name=f'{label} {value}',exact=True).click()
                assert float(p.locator('#'+key).input_value())==value
                images.append(p.locator('#sample').screenshot())
            assert changed(*images),'Axis pixel proof '+key
        for key,v in [('wght',625),('opsz',21),('ROND',76),('size',49),('leading',1.4),('tracking',.02)]:slider(key,v)
        v=p.locator('#sample').evaluate("e=>[...['fontWeight','fontVariationSettings','fontSize','lineHeight','letterSpacing','fontSynthesis'].map(k=>getComputedStyle(e)[k])]")
        assert v[0]=='625' and '76' in v[1] and '21' in v[1] and v[2]=='49px' and v[5]=='none',v
        assert abs(float(v[3][:-2])-68.6)<.1 and abs(float(v[4][:-2])-.98)<.01,v
        p.locator('#reset').click();assert p.locator('#opsz').is_disabled()
        tab('compare');p.locator('#latin-input').fill('Affetto -> PDF 104')
        ready();check_fonts('#original','Allo');check_fonts('#latin','Velioo')
        assert p.locator('#original').inner_text()==p.locator('#latin').inner_text()
        assert p.locator('#matrix .cell span').count()==27
        p.locator('#matrix').screenshot(path=ROOT/'proofs/matrix.png')
        tab('features')
        rows=[]
        for f in files:
            select(f)
            stressed=' '.join(c+'\u0301' for c in 'АЕЁИОУЫЭЮЯаеёиоуыэюя')
            p.locator('#combined').fill(allchars+' '+stressed+' Ёё Йй PDF готов — счёт № 104 на 1 290 ₽')
            ready()
            used=check_fonts('#combined','Velioo')
            assert len(used)==1,(f['file'],used)
            with TTFont(ROOT/f['relative']) as sfnt:
                if f['axes']:
                    # DirectWrite names an instantiated optical size separately.
                    assert used[0]['familyName']==f['family'],(f['file'],used)
                else:
                    assert used[0]['postScriptName']==sfnt['name'].getDebugName(6),(f['file'],used)
            requested=responses[url+f['relative']]
            assert requested.ok and hashlib.sha256(requested.body()).hexdigest()==f['sha256']
            rows.append([f['file'],used[0]['postScriptName'],used[0]['glyphCount'],f['sha256']])
        p.select_option('#family','full');ready()
        # Render the two actual feature-card settings, in the identical pixel box.
        p.evaluate("""() => {let e=document.createElement('div');e.id='pixel-proof';Object.assign(e.style,
          {position:'fixed',zIndex:100,left:'20px',top:'20px',width:'750px',height:'128px',
           padding:'10px',background:'#fff',color:'#000',whiteSpace:'pre',fontSynthesis:'none'});document.body.append(e)}""")
        fixture=p.locator('#pixel-proof');feature_tags=[]
        for tag in json.loads((ROOT/'demo/features.json').read_text(encoding='utf8')):
            shots=[]
            for on in [0,1]:
                s=p.locator(f'.effect[data-tag="{tag}"][data-on="{on}"]')
                s.evaluate("""e=>{let t=document.querySelector('#pixel-proof'),sty=getComputedStyle(e);
                  t.textContent=e.textContent;for(const k of ['fontFamily','fontWeight','fontStyle','fontFeatureSettings',
                  'fontVariationSettings','letterSpacing'])t.style[k]=sty[k];t.style.fontSize='48px';t.style.lineHeight='1'}""")
                ready();shots.append(fixture.screenshot())
            assert changed(*shots),'No visual difference: '+tag
            feature_tags.append(tag)
        p.locator('#pixel-proof').evaluate('e=>e.remove()')
        p.locator('#f-tnum').check();p.locator('#f-zero').check()
        assert all(t in p.locator('#combined').evaluate('e=>getComputedStyle(e).fontFeatureSettings') for t in ['tnum','zero'])
        tab('compare')
        ready()
        p.locator('#review-sheet').screenshot(path=ROOT/'proofs/reading.png')
        check_fonts('#review-sheet div:last-child','Velioo')
        p.locator('#oblique-details summary').click();ready()
        p.locator('#oblique-proof').screenshot(path=ROOT/'proofs/obliques.png')
        for n in range(1,10):
            used=check_fonts(f'#oblique-proof > div:nth-child({n}) > div','Velioo')
            assert 'Oblique' in used[0]['postScriptName'],used
        tab('type');p.locator('#reset').click()
        p.context.grant_permissions(['clipboard-read','clipboard-write'],origin=url.rstrip('/'))
        p.locator('#copy').click()
        p.wait_for_function("document.getElementById('copy').textContent==='Скопировано'")
        assert p.evaluate('navigator.clipboard.readText()').replace('\r\n','\n')==p.locator('#css').text_content()
        p.set_viewport_size({'width':375,'height':812});ready()
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        p.screenshot(path=ROOT/'proofs/demo-mobile.png')
        assert not failures,failures
        data=dict(browser=browser.version,files=rows,features=feature_tags,summary=[
            '20 WOFF2 загружены по HTTP. SHA-256 совпали с файловой проверкой. Для каждой сборки Edge подтвердил один загруженный Velioo на русском и смешанном тексте, включая комбинируемые знаки.',
            'У всех 22 пар визуально различаются состояния в пиксельной проверке. Проверены набор своего текста, 5 пресетов, сброс, 6 регуляторов, автоматический opsz и копирование CSS.',
            'Синхронное сравнение использует Allo и Velioo. Проверены 27 ячеек матрицы, переключение 18 статических начертаний, Friendly и полного файла. При ширине 375 px нет горизонтальной прокрутки страницы.'])
        (ROOT/'demo/browser.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        print('Browser passed:',len(rows),'files,',len(feature_tags),'visual toggles')
        browser.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--url',default='http://localhost:8743/');p.add_argument('--channel',default='msedge')
    a=p.parse_args();run(a.url,a.channel)
