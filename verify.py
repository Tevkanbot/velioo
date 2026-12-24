"""Inspect every installable/web file and compare it to a locally compiled Allo."""
import argparse
import hashlib
import io
import itertools
import json
import math
import shutil
from pathlib import Path
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from drawing import ROOT, CYRILLIC, paths
from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges

SIGNS='«»„“”—–−№₽ \u00a0\u202f\u0301\u0306\u0308'
VOWELS='АЕЁИОУЫЭЮЯЄІЇӘӨҰҮаеёиоуыэюяєіїәөұү'
CHECK=sorted(set(map(ord,CYRILLIC+SIGNS)))
LOCATIONS=list(itertools.product([100,550,900],[9,20,32],[0,50,100]))+[(400,14,50),(780,14,10),(800,32,30)]
FEATURES=json.loads((ROOT/'demo/features.json').read_text(encoding='utf8'))
LATIN={'ss01':'avatar','case':'(A-Z)','calt':'(ABC) -> (PDF)','mark':'x\u0301','mkmk':'x\u0301\u0308','kern':'AVATAR','sups':'m2'}

def buffer_font(tt):
    data=io.BytesIO()
    flavor=tt.flavor
    tt.flavor=None
    tt.save(data)
    tt.flavor=flavor
    return hb.Font(hb.Face(data.getvalue()))

def shape(font,tt,text,feat=None,script=None):
    buf=hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    if script:buf.script=script
    hb.shape(font,buf,feat or {})
    return [(tt.getGlyphName(i.codepoint),p.x_advance,p.y_advance,p.x_offset,p.y_offset)
            for i,p in zip(buf.glyph_infos,buf.glyph_positions)]

def signature(gs,n):
    pen=RecordingPen()
    gs[n].draw(pen)
    return gs[n].width,pen.value

def require(ok,msg):
    if not ok:raise AssertionError(msg)

def inspect(path,refpath):
    f=TTFont(path);ref=TTFont(refpath)
    cmap=f.getBestCmap();base=ref.getBestCmap()
    require(set(CHECK)<=cmap.keys(),f'missing {set(CHECK)-cmap.keys()}')
    require(all(cmap[k]==v for k,v in base.items()),'original cmap')
    axes=lambda t:[dict(tag=a.axisTag,min=a.minValue,default=a.defaultValue,max=a.maxValue) for a in t['fvar'].axes] if 'fvar' in t else []
    axes_here=axes(f);require(axes_here==axes(ref),'axes')
    vertical=lambda t:tuple(getattr(t[k],a) for k,a in [('hhea','ascent'),('hhea','descent'),('hhea','lineGap'),('OS/2','sTypoAscender'),('OS/2','sTypoDescender')])
    require(vertical(f)==vertical(ref),'line metrics')
    os2=f['OS/2']
    require((os2.usWinAscent,os2.usWinDescent)==(2350,560),'Windows clipping bounds')
    require(os2.getUnicodeRanges()==intersectUnicodeRanges(cmap),'OS/2 ranges')
    require(not os2.ulCodePageRange1&8 and os2.achVendID=='VLIO','OS/2 vendor or code page')
    require('1.0.3-ru.2' in f['name'].getDebugName(5),'release-specific version')
    gs=f.getGlyphSet();original=ref.getGlyphSet()
    for n in ref.getGlyphOrder():
        require(n in gs and signature(gs,n)==signature(original,n),'outline or advance '+n)
        require(f['hmtx'][n]==ref['hmtx'][n],'horizontal metric '+n)
    if 'gvar' in f:
        for n in ref.getGlyphOrder():
            require(f['gvar'].variations.get(n,[])==ref['gvar'].variations.get(n,[]),'shared variation '+n)
    tags=lambda t:{r.FeatureTag for table in ['GSUB','GPOS'] for r in t[table].table.FeatureList.FeatureRecord}
    require(tags(f)==tags(ref)==set(FEATURES),'feature list')
    for table in ['GSUB','GPOS']:
        require('cyrl' in [s.ScriptTag for s in f[table].table.ScriptList.ScriptRecord],table+' cyrl')
    h,hr=buffer_font(f),buffer_font(ref)
    for text in ['(X́X)','(Ä́A)','[P̈]','X́+X']:
        require(shape(h,f,text)==shape(hr,ref,text),'original Latin mark context '+text)
    for tag,(_,sample,_) in FEATURES.items():
        sample=sample.replace('\n',' ')
        clean=LATIN.get(tag,sample)
        for on in [0,1]:
            setting={'calt':0} if tag=='case' else {}
            setting[tag]=on
            # Replace unrelated Russian labels with common Latin glyphs for the reference proof.
            ascii_sample=''.join(c for c in clean if ord(c) in base)
            require(shape(h,f,ascii_sample,setting,'Latn')==shape(hr,ref,ascii_sample,setting,'Latn'),'reference shaping '+tag)
        baseline={'calt':0} if tag=='case' else {}
        require(shape(h,f,sample,{**baseline,tag:0})!=shape(h,f,sample,{**baseline,tag:1}),'invisible feature sample '+tag)
    from prepare import COMPACT_BASES
    for ch in VOWELS:
        seq=shape(h,f,ch+'\u0301',script='Cyrl')
        stress='acutecomb.velioo' if ch in COMPACT_BASES else 'acutecomb'
        require(len(seq)==2 and seq[1][0]==stress and seq[1][1]==0 and seq[1][3]!=0,'stress '+ch)
    for a,b in [('Ё','Ё'),('ё','ё'),('Й','Й'),('й','й'),('Ў','Ў'),('ў','ў'),('Ї','Ї'),('ї','ї'),
                ('Ё́','Ё́'),('ё́','ё́'),('Ї́','Ї́'),('ї́','ї́')]:
        require(shape(h,f,a)==shape(h,f,b),'NFD '+a)
    for latin,cyrl in [('a+1','а+1'),('a−1','а−1')]:
        require(shape(h,f,latin)[1][0]==shape(h,f,cyrl)[1][0],'operator script parity')
    for text,operator in [('а́+1','plus'),('ё́−1','minus')]:
        require(operator in [g[0] for g in shape(h,f,text)],'operator after stress')
    require('rightArrow' not in [g[0] for g in shape(h,f,'ё́->нет')],'compact mark is not a delimiter')
    require([r[0] for r in shape(h,f,'(А́А)')][::4]==['parenleft.case','parenright.case'],'marked case')
    require(shape(h,f,'Il10',{'ss02':1})!=shape(h,f,'Il10',{'ss02':0}),'identifier alternatives')
    require(shape(h,f,'а',{'ss01':1})[0][0]=='uni0430.ss01','Russian ss01')
    require('parenleft.case' in [x[0] for x in shape(h,f,'(МИР)')],'contextual caps')
    require('rightArrow' in [x[0] for x in shape(h,f,'да -> нет')],'arrow')
    require('rightArrow' not in [x[0] for x in shape(h,f,'да->нет')],'inline arrow guard')
    figures=shape(h,f,'0123456789',{'tnum':1,'zero':1})
    require('slash' in figures[0][0] and len({x[1] for x in figures})==1,'tnum+zero')
    tested=set()
    stress_heights=[]
    dots_clearance=[]
    for w,o,r in (LOCATIONS if axes_here else [(f['OS/2'].usWeightClass,14,50)]):
        loc={k:v for k,v in [('wght',w),('opsz',o),('ROND',r)] if k in {axis['tag'] for axis in axes_here}}
        if tuple(loc.items()) in tested:continue
        tested.add(tuple(loc.items()))
        gs=f.getGlyphSet(location=loc)
        h.set_variations(loc)
        for ch in CYRILLIC:
            g=gs[cmap[ord(ch)]]
            p=BoundsPen(gs);g.draw(p)
            require(p.bounds and all(math.isfinite(x) for x in p.bounds),'empty/invalid '+ch)
            x0,y0,x1,y1=p.bounds
            require(x1>x0 and y1>y0 and g.width>0 and y0>=-f['OS/2'].usWinDescent-1 and y1<=f['OS/2'].usWinAscent+1,'bounds '+ch)
        for ch in VOWELS:
            left,mark=shape(h,f,ch+'\u0301')
            base_box=BoundsPen(gs);gs[left[0]].draw(base_box)
            accent_box=BoundsPen(gs);gs[mark[0]].draw(accent_box)
            x=left[1]+mark[3]+(accent_box.bounds[0]+accent_box.bounds[2])/2
            require(base_box.bounds[0]<x<base_box.bounds[2],'stress outside base '+ch)
            require(accent_box.bounds[1]+mark[4]>base_box.bounds[3],'stress collision '+ch)
            top=round(accent_box.bounds[3]+mark[4])
            require(top<=os2.usWinAscent,'stress above Windows metrics '+ch)
            stress_heights.append(top)
        for ch,base in [('Ё','E'),('ё','e')]:
            box=BoundsPen(gs)
            gs[base].draw(box)
            dots=[]
            for contour in paths(gs,cmap[ord(ch)]):
                ends=[edge[0] for edge in contour]
                if ends and min(p.imag for p in ends)>box.bounds[3]:
                    dots.append((min(p.real for p in ends),max(p.real for p in ends),min(p.imag for p in ends)))
            require(len(dots)==2,'two dots '+ch)
            left,right=sorted(dots)
            horizontal=right[0]-left[1]
            vertical=min(left[2],right[2])-box.bounds[3]
            require(horizontal>=105 and vertical>=98,'dot clearance '+ch)
            dots_clearance.append([round(horizontal),round(vertical)])
    family=f['name'].getDebugName(16) or f['name'].getDebugName(1)
    style=f['name'].getDebugName(17) or f['name'].getDebugName(2)
    require('Velioo' in family,'family name')
    require('Josh Puckett' in f['name'].getDebugName(0),'copyright')
    return dict(file=path.name,relative=path.relative_to(ROOT).as_posix(),family=family,style=style,
                axes=axes_here,weight=f['OS/2'].usWeightClass,italic=bool(f['post'].italicAngle),
                cmap=len(cmap),glyphs=len(f.getGlyphOrder()),shared=len(ref.getGlyphOrder()),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),refSha256=hashlib.sha256(refpath.read_bytes()).hexdigest(),
                locations=len(tested),highestStress=max(stress_heights),
                minDotGap=min(d[0] for d in dots_clearance),minDotRise=min(d[1] for d in dots_clearance),
                tests=['cmap','контуры и метрики Allo','22 фичи HarfBuzz',f'{len(VOWELS)} гласных с ударением','NFC/NFD',
                       f'границы кириллицы в {len(tested)} положениях'])

def css(files):
    blocks=[]
    for f in files:
        if not f['file'].endswith('.woff2'):continue
        family='Velioo'+('' if len(f['axes'])==3 else ' Friendly' if f['axes'] else ' Static')
        families=[family]
        if f['italic']:families+=['Velioo','Velioo Friendly']
        for fam in families:
            blocks.append('@font-face {\n  font-family: "'+fam+'";\n  src: url("./'+f['relative']+'") format("woff2");\n  font-weight: '+('100 900' if f['axes'] else str(f['weight']))+';\n  font-style: '+('italic' if f['italic'] else 'normal')+';\n  font-display: swap;\n}')
    return '\n\n'.join(blocks)+'\n\n.velioo { font-family: "Velioo", sans-serif; font-synthesis: none; }\n'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--reference',type=Path,default=ROOT/'upstream/fonts')
    args=p.parse_args()
    paths=sorted(p for p in (ROOT/'fonts').rglob('*') if p.suffix in ['.ttf','.otf','.woff2'] and p.parent.name not in {'ui','office'})
    require(len(paths)==39,'39 expected files')
    files=[]
    for path in paths:
        ref=args.reference/path.parent.name/path.name.replace('Velioo','Allo')
        print(path.name,flush=True)
        files.append(inspect(path,ref))
    from check_spacing import GRID, assert_clearances
    spacing=assert_clearances(ROOT/'fonts/variable/VeliooVariable.ttf',
        [dict(wght=w,opsz=o,ROND=r) for w,o,r in GRID])
    for path in sorted((ROOT/'fonts/otf').glob('*.otf')):
        print('Spacing',path.name,flush=True)
        assert_clearances(path,[{}])
    ui_path=ROOT/'fonts/ui/VeliooUI.woff2'
    ui=TTFont(ui_path)
    require(set(CHECK)<=ui.getBestCmap().keys() and not any(cp>=0xE000 for cp in ui.getBestCmap()),'UI subsets')
    require([(a.axisTag,a.minValue,a.maxValue) for a in ui['fvar'].axes]==[('wght',400,700)],'UI axes')
    require(ui_path.stat().st_size<165_000,'UI budget')
    assert_clearances(ui_path,[{'wght':w} for w in [400,550,700]])
    office=[]
    for style,weight,italic in [('Regular',400,False),('Bold',700,False),('Oblique',400,True),('BoldOblique',700,True)]:
        path=ROOT/'fonts/office'/f'VeliooOffice-{style}.ttf'
        font=TTFont(path)
        require('glyf' in font and 'fvar' not in font,'Office static TrueType')
        require(set(CHECK)<=font.getBestCmap().keys(),'Office coverage '+style)
        require(font['OS/2'].fsType==0 and font['OS/2'].usWeightClass==weight,'Office embedding and weight '+style)
        require(bool(font['OS/2'].fsSelection&1)==italic,'Office italic bit '+style)
        require(font['name'].getDebugName(1)=='Velioo Office','Office style link')
        require('1.0.3-ru.2' in font['name'].getDebugName(5),'Office version')
        require('Josh Puckett' in font['name'].getDebugName(0),'Office copyright')
        assert_clearances(path,[{}])
        office.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    report=dict(files=files,coverage=CHECK,summary=[
        f'39 файлов проверены через FontTools и HarfBuzz {hb.version_string()}. Во всех есть {len(CYRILLIC)} кириллические буквы, знаки и пробелы из таблицы.',
        'Общие контуры, ширины и боковые поля совпали с локальной сборкой Allo v1.0.3. У вариативных файлов сравнены и дельты общих глифов.',
        'В 22 образцах переключение изменило глифы, позиции или ширины. На общем наборе результат совпал с эталоном в обоих состояниях.',
        f'Ударение проверено на {len(VOWELS)} гласных. Ёё, Йй, Ўў и Її дают одинаковые глифы и позиции в NFC и NFD. Проверены регистр, стрелки и сочетание tnum + zero.',
        'Контуры и вертикальные границы русских букв проверены в 30 положениях полного файла, а также в Friendly и во всех статических начертаниях.'])
    report['spacing']=spacing
    report['ui']={'file':ui_path.name,'bytes':ui_path.stat().st_size,
                  'sha256':hashlib.sha256(ui_path.read_bytes()).hexdigest(),
                  'coverage':len(ui.getBestCmap()),'weights':[400,700]}
    report['office']=office
    report['summary'].append(f'Кернинг проверен на {spacing[0]["pairs"]} кириллических и смешанных парах, включая сечения ниже базовой линии. Перебраны {len(spacing)} положений осей, 18 статических OTF и три веса комплекта UI.')
    report['summary'].append(f'VeliooUI.woff2 занимает {ui_path.stat().st_size} байт. Вес 400–700, оптический размер 14, скругление 50.')
    report['summary'].append('Четыре TrueType Velioo Office проверены на покрытие, признаки начертания, разрешённое встраивание и просветы.')
    (ROOT/'demo/report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    (ROOT/'velioo.css').write_text(css(files),encoding='utf8')
    shutil.copytree(args.reference/'webfonts',ROOT/'demo/reference',dirs_exist_ok=True)
    print('Passed',len(files),'files',flush=True)
if __name__=='__main__':main()
