"""Verify the shipped file directly in a Chromium browser, with HTTP blocked."""
import argparse
import base64
import hashlib
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent


def check(channel, write):
    woffs=sorted((ROOT/'fonts/webfonts').glob('*.woff2'))
    html=(ROOT/'Velioo.html').read_text(encoding='utf-8')
    embedded=json.loads(re.search(r'^const fontData=(.*);$',html,re.M)[1])
    expected=woffs+list((ROOT/'demo/reference').glob('*.woff2'))+[ROOT/'fonts/ui/VeliooUI.woff2']
    assert set(embedded)=={path.name for path in expected}
    for path in expected:
        assert base64.b64decode(embedded[path.name],validate=True)==path.read_bytes(),path.name
    remote=[]
    errors=[]
    with sync_playwright() as pw:
        firefox=channel=='firefox'
        browser=pw.firefox.launch(headless=True) if firefox else pw.chromium.launch(channel=channel,headless=True)
        page=browser.new_page(viewport={'width':1320,'height':900})
        page.on('request',lambda request:remote.append(request.url) if request.url.startswith(('http:','https:')) else None)
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('http*://**/*',lambda route:route.abort())
        page.goto((ROOT/'Velioo.html').as_uri(),wait_until='load')
        page.wait_for_function("document.getElementById('load').textContent==='Загружен'")
        if not firefox:
            session=page.context.new_cdp_session(page)
            session.send('DOM.enable')
            session.send('CSS.enable')
            dom=session.send('DOM.getDocument')['root']['nodeId']

        def used(sel):
            node=session.send('DOM.querySelector',{'nodeId':dom,'selector':sel})['nodeId']
            return session.send('CSS.getPlatformFontsForNode',{'nodeId':node})['fonts']

        def open_tab(tab):
            page.locator(f'button[data-page="{tab}"]').click()
            page.evaluate('document.fonts.ready')

        def wait_font():
            page.wait_for_function("document.getElementById('load').textContent==='Загружен'")

        rows=[]
        # Copy each active specimen style to a text node, so CDP can inspect
        # every rendered face without textarea implementation details.
        page.evaluate("document.body.insertAdjacentHTML('beforeend','<p id=face-check></p>')")
        for path in woffs:
            family='full' if path.name=='VeliooVariable.woff2' else 'friendly' if 'Friendly' in path.name else 'static'
            page.locator('#family').select_option(family)
            if family=='static':
                page.locator('#style').select_option(path.name)
            wait_font()
            page.evaluate("""() => {
              const target=document.getElementById('face-check'), source=getComputedStyle(document.getElementById('sample'));
              for(const key of ['fontFamily','fontWeight','fontStyle','fontVariationSettings','fontOpticalSizing'])
                target.style[key]=source[key];
              target.textContent='Тёплый · Блок · Київ · Мінск · Әлия · Ё́лка';
            }""")
            page.evaluate('document.fonts.ready')
            if not firefox:
                faces=used('#face-check')
                assert len(faces)==1 and faces[0]['isCustomFont'] and 'Velioo' in faces[0]['familyName'],(path.name,faces)
                rows.append([path.name,faces[0]['postScriptName'],faces[0]['glyphCount'],hashlib.sha256(path.read_bytes()).hexdigest()])
        page.locator('#face-check').evaluate('node => node.remove()')
        page.locator('#reset').click()
        wait_font()
        page.locator('#auto').uncheck()
        value=page.locator('#opsz-number')
        value.fill('31.4')
        value.press('Tab')
        assert '"opsz" 31.4' in page.locator('#sample').evaluate('node => getComputedStyle(node).fontVariationSettings')
        page.locator('#wght-number').fill('750')
        page.locator('#wght-number').press('Tab')
        assert page.locator('#wght').input_value()=='750'
        if not firefox:
            number=session.send('DOM.querySelector',{'nodeId':dom,'selector':'#wght-number'})['nodeId']
            ax=session.send('Accessibility.getPartialAXTree',{'nodeId':number})['nodes'][0]
            assert ax['role']['value']=='spinbutton' and 'Насыщенность' in ax['name']['value'],ax
        assert page.locator('.stops button').evaluate_all('buttons => buttons.every(b=>b.offsetHeight>=24&&b.offsetWidth>=24)')
        btn=page.locator('button[data-page=type]')
        before=btn.evaluate('node=>getComputedStyle(node).backgroundColor')
        btn.hover()
        assert btn.evaluate('node=>getComputedStyle(node).backgroundColor')!=before
        assert btn.evaluate('node=>getComputedStyle(node).backgroundColor')=='rgb(52, 70, 51)'
        open_tab('compare')
        if not firefox:
            assert any(face['isCustomFont'] and 'Allo' in face['familyName'] for face in used('#original'))
        if write:
            page.locator('#review-sheet').screenshot(path=str(ROOT/'proofs/reading.png'))
            page.locator('#matrix').screenshot(path=str(ROOT/'proofs/matrix.png'))
            page.locator('#oblique-details > summary').click()
            page.locator('#oblique-proof').screenshot(path=str(ROOT/'proofs/obliques.png'))
        open_tab('features')
        page.locator('#f-tnum').check()
        assert 'tnum' in page.locator('#combined').evaluate('node=>getComputedStyle(node).fontFeatureSettings')
        open_tab('products')
        assert page.evaluate('document.fonts.check(\'14px "Velioo UI"\',"Ё́лка, Київ, Әлия")')
        if not firefox:
            assert used('#first-screen .short-row') and all('Velioo UI' in f['familyName'] for f in used('#first-screen .short-row'))
            assert all(f['isCustomFont'] for f in used('#products [lang=uk]'))
            assert all(f['isCustomFont'] for f in used('#products [lang=be]'))
            assert all(f['isCustomFont'] for f in used('#products [lang=kk]'))
            assert all(not f['isCustomFont'] for f in used('#products [lang=el]'))
            assert all(not f['isCustomFont'] for f in used('#products [lang=ja]'))
        assert '0' in page.locator('#query').evaluate('e=>getComputedStyle(e).fontFeatureSettings')
        assert 'ss02' in page.locator('.velioo-id').evaluate('e=>getComputedStyle(e).fontFeatureSettings')
        if not firefox:
            assert any(f['isCustomFont'] and 'Oblique' in f['postScriptName'] for f in used('.doc-proof em:first-of-type'))
        # The focal line fits the clipped product component under its shipped
        # line-height. Compare the pixels with unrestricted overflow.
        row=page.locator('#first-screen .short-row')
        parent=page.locator('#first-screen')
        clipped=parent.screenshot()
        row.evaluate("e=>e.style.overflow='visible'")
        visible=parent.screenshot()
        assert clipped==visible,'accent or descender crosses the clipped row'
        row.evaluate("e=>{e.style.lineHeight='0.9';e.style.overflow='hidden'}")
        cropped=parent.screenshot()
        row.evaluate("e=>e.style.overflow='visible'")
        assert cropped!=parent.screenshot(),'negative clipping control did not trigger'
        row.evaluate("e=>{e.style.removeProperty('overflow');e.style.removeProperty('line-height')}")
        fallback=page.locator('#simulate-fallback')
        fallback.check()
        page.evaluate('document.fonts.ready')
        if not firefox:
            assert all(not f['isCustomFont'] for f in used('#first-screen .short-row'))
            assert all(not f['isCustomFont'] for f in used('#first-screen [lang=uk]'))
            assert all(not f['isCustomFont'] for f in used('#first-screen .velioo-id'))
        fallback.uncheck()
        page.evaluate('document.fonts.ready')
        widths=page.evaluate("""async () => {
          const ui=document.querySelector('#first-screen');
          const s=document.createElement('span');
          s.style='position:absolute;white-space:nowrap;font-size:14px';
          s.textContent='Настройки поиска';ui.append(s);
          const w=getComputedStyle(s).fontFamily;
          const exact=s.getBoundingClientRect().width;
          s.style.fontFamily='Arial';const raw=s.getBoundingClientRect().width;
          s.style.fontFamily='"Velioo UI fallback",Arial';await document.fonts.load('14px "Velioo UI fallback"','Настройки поиска');
          const tuned=s.getBoundingClientRect().width;s.remove();
          return [exact,raw,tuned,w];
        }""")
        assert abs(widths[0]-widths[2]) < abs(widths[0]-widths[1]),widths
        if write:
            page.locator('#products').screenshot(path=str(ROOT/'proofs/products.png'))
            print_style = page.add_style_tag(content='''@page { size: A4; margin: 14mm; }
                header,footer,.heading,#simulate-fallback,.product-control{display:none!important}
                main{padding:0}
                #products h2{break-after:avoid}
                .product-sample{break-inside:avoid}
                .slide-proof div{font-size:46px}''')
            page.pdf(path=str(ROOT/'proofs/products.pdf'),prefer_css_page_size=True,print_background=True)
            print_style.evaluate('node => node.remove()')
        open_tab('type')
        page.locator('#reset').click()
        if write:
            page.screenshot(path=str(ROOT/'proofs/demo-desktop.png'))
        for width in [320,375,700]:
            page.set_viewport_size({'width':width,'height':850})
            for tab in ['type','compare','features','products']:
                open_tab(tab)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,tab)
        open_tab('type')
        if write:
            page.set_viewport_size({'width':375,'height':850})
            page.screenshot(path=str(ROOT/'proofs/demo-mobile.png'))
        assert not remote and not errors,(remote,errors)
        evidence=dict(browser=browser.version,files=rows,summary=[
            f'{len(woffs)} основных WOFF2 загружены напрямую из автономного HTML. Сетевых запросов нет.',
            'Отдельно проверены UI-файл, поддержка ru/uk/be/kk, fallback для греческого и японского, статический Oblique в документе.',
            'Проверены точный ввод, размеры кнопок, контраст активного наведения и четыре вкладки на ширинах 320, 375 и 700 px.',
            f'Ширина «Настройки поиска» при 14 px: Velioo UI {widths[0]:.1f}, Arial {widths[1]:.1f}, запасной с поправкой {widths[2]:.1f} px.'])
        if write:
            (ROOT/'demo/browser.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(evidence['summary'],ensure_ascii=False), flush=True)
        browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--channel',default='msedge')
    parser.add_argument('--report',action='store_true',help='Write screenshots and JSON evidence')
    args=parser.parse_args()
    if args.channel=='firefox' and args.report:
        parser.error('PDF and rendered-font evidence use Chromium')
    check(args.channel,args.report)
