"""Regenerate the editable Velioo source tree from a clean tagged Allo source tree."""
import argparse
from collections import ChainMap
from concurrent.futures import ProcessPoolExecutor
from math import ceil
import plistlib
import re
import shutil
from pathlib import Path

import ufoLib2
from booleanOperations import union
from fontTools.misc.transform import Transform
from fontTools.ufoLib import UFOWriter
from fontTools.ufoLib.kerning import lookupKerningValue
from fontTools.pens.transformPen import TransformPen
from ufoLib2.objects import Anchor, Component, Glyph
from drawing import CYRILLIC, UPPER, EXTRA_UPPER, SHARED, ROOT, Drawing, name
from spacing import clearance, edge_profile

WEIGHTS='Thin ExtraLight Light Regular Medium SemiBold Bold ExtraBold Black'.split()
ALT='uni0430.ss01'
DOTS='dieresis.velioo'
STRESS='acutecomb.velioo'
COMPACT_BASES='ЁёЇїЙйЎў'
WIN_ASCENT=2350
WIN_DESCENT=560
# Left and right optical neighbours, expressed using Allo's spacing classes.
EDGES = dict(zip('БГДЖЗИЙКЛПУФЦЧШЩЪЫЬЭЮЯбвгджзийклмнптфцчшщъыьэюя',
    'HP HT AA XX SS HH HH HK AA HH YY OO HH HH HH HH TP HP HP CO HO RH oo nn rf aa xx ss nn nn nk aa nn nn nn TT oo nn nn nn nn rn nn nn co no an'.split()))
SPECIAL={'То':-100,'Та':-105,'Те':-96,'Тя':-69,'ЛТ':-64,'ГА':-106,'Го':-115,'Га':-104,
         'Гд':-64,'УА':-102,'Ул':-64,'Уо':-78,'Уд':-54,'Ра':-34,'РД':-78,'РЛ':-73,
         'ФА':-42,'АУ':-65,'ДА':-12,'жу':-18,'жа':-18,'Ля':-16,'тя':-20,'ру':-12,
         'то':-26,'та':-23,'те':-22,'тё':-22}
# A lowercase т has an x-height crossbar. Capital T's large overhang and
# its Latin kerning compress neighbouring Cyrillic stems at display sizes.
EDGES['т']='--'
EDGES['л']='An'
EDGES['д']='A-'
EDGES['Д']='A-'
EDGES['Л']='AH'
EDGES.update({'Б':'HH','Ъ':'TH','Ь':'HH','Ы':'HH','Ғ':'HT','ґ':'rr',
              'Є':'CC','Ө':'OO','Ә':'OO','Қ':'HK','Ң':'HH','Ґ':'HT','Ұ':'YY','Ү':'YY','Һ':'HH'})


def balance_narrow_stress(f, glyph, base, italic):
    accent=f['acutecomb']
    accent_box=accent.getBounds(f)
    anchor=next(a for a in accent.anchors if a.name=='_top')
    offset=(accent_box.xMin+accent_box.xMax)/2-anchor.x
    if italic:
        profile=edge_profile(f,base)
        left,right=profile[max(profile)]
    else:
        box=f[base].getBounds(f)
        left,right=box.xMin,box.xMax
    top=next(a for a in glyph.anchors if a.name=='top')
    top.x=round((left+right)/2-offset)


def compact_marks(design, drawn):
    """Give Cyrillic dots and stress their own optical sizes, preserving Latin."""
    f=design.ufo
    mark=f['dieresiscomb']
    source=mark.getBounds(f)
    mid=(source.xMin+source.xMax)/2
    dots=Glyph(DOTS)
    display=max(0,design.opsz-14)/18
    # Text retains the original dot weight for rasterization at UI sizes.
    # Display trades some dot weight for a larger gap at heavy weights.
    scale=.98-.21*display
    gap=160+40*display
    rise=144-16*display
    for contour in sorted(mark.contours,key=lambda c:c.getBounds(f).xMin):
        bounds=contour.getBounds(f)
        center=(bounds.xMin+bounds.xMax)/2
        sign=-1 if center<mid else 1
        desired=mid+sign*(gap/2+(bounds.xMax-bounds.xMin)*scale/2)
        contour.draw(TransformPen(dots.getPen(),(scale,0,0,scale,desired-center*scale,-source.yMin*scale)))
    height=dots.getBounds().yMax
    for ch,base,latin in [('Ё','E','Edieresis'),('ё','e','edieresis')]:
        g=drawn[ch]
        base_box=f[base].getBounds(f)
        anchor=next(a for a in f[latin].anchors if a.name=='top')
        y=round(base_box.yMax+rise)
        g.components[:]=[Component(base),Component(DOTS,Transform().translate(round(anchor.x-mid),y))]
        next(a for a in g.anchors if a.name=='top').y=round(y+height-20)
    acute=f['acutecomb']
    stress=Glyph(STRESS)
    anchor=next(a for a in acute.anchors if a.name=='_top')
    for ch in 'Іі':
        balance_narrow_stress(f,drawn[ch],SHARED[ch],design.italic)
    scale=.69
    acute.draw(TransformPen(stress.getPen(),(scale,0,0,scale,anchor.x*(1-scale),anchor.y*(1-scale))))
    stress.anchors=[Anchor(round(anchor.x+(a.x-anchor.x)*scale),round(anchor.y+(a.y-anchor.y)*scale),name=a.name)
                    for a in acute.anchors]
    return dots,stress

def accented(f,base,mark,char):
    base_top=next(a for a in base.anchors if a.name=='top')
    anchors={a.name:a for a in f[mark].anchors}
    dx,dy=base_top.x-anchors['_top'].x,base_top.y-anchors['_top'].y
    g=Glyph(name(char),unicodes=[ord(char)],width=base.width)
    g.components.extend([Component(base.name),Component(mark,Transform().translate(dx,dy))])
    g.anchors=[Anchor(a.x,a.y,name=a.name) for a in base.anchors if a.name!='top']
    g.anchors.append(Anchor(anchors['top'].x+dx,anchors['top'].y+dy,name='top'))
    return g

def shapes(design):
    f=design.ufo
    drawn={ch:design.glyph(ch) for ch in CYRILLIC if ch not in 'ЙйЎў'}
    for base,ch in [('И','Й'),('и','й'),('У','Ў'),('у','ў')]:
        drawn[ch]=accented(f,drawn[base],'brevecomb',ch)
    alt=Glyph(ALT,width=f['a.1'].width)
    alt.components.append(Component('a.1'))
    alt.anchors=[Anchor(a.x,a.y,name=a.name) for a in f['a.1'].anchors]
    return list(drawn.values())+[alt,*compact_marks(design,drawn)]

def features(text):
    text=text.replace('languagesystem latn dflt;', 'languagesystem latn dflt;\nlanguagesystem cyrl dflt;')
    for cls,chars in [('CAPS',UPPER+EXTRA_UPPER),('NOT_SPACE',CYRILLIC),('NOT_BRACKET',CYRILLIC)]:
        text=text.replace('@'+cls+' = [','@'+cls+' = ['+' '.join(map(name,chars))+' ')
    lower=' '.join(map(name,dict.fromkeys(CYRILLIC.lower())))
    text=text.replace("ignore sub [a aacute", f"ignore sub [{lower} {ALT} a aacute")
    text=text.replace('@NOT_SPACE = [',f'@NOT_SPACE = [{STRESS} ')
    text=text.replace('@CAPS = [',f'@VELIOO_LOWER = [{lower} {ALT}];\n@CAPS = [')
    cap_class='@VELIOO_CAPS'
    text=text.replace('@CAPS = [',f'{cap_class} = ['+' '.join(map(name,UPPER+EXTRA_UPPER))+'];\n@CAPS = [')
    # Apply mark-skipping only where there is a Cyrillic capital. Latin has
    # existing contextual rules whose literal decomposed shaping must survive.
    near=text.split('lookup nearCaps {',1)[1].split('} nearCaps;',1)[0]
    marked=[]
    for rule in near.splitlines():
        if rule.strip().startswith('sub ') and '@CAPS' in rule:
            bits=rule.split('@CAPS')
            for slot in range(1,len(bits)):
                marked.append('@CAPS'.join(bits[:slot])+cap_class+'@CAPS'.join(bits[slot:]))
    close=[]
    for count in range(1,15):
        for pos in range(count):
            context=['@NOT_BRACKET']*count
            context[pos]=cap_class
            close.append("    sub @OPEN_CASE "+" ".join(context)+" @CLOSE' by @CLOSE_CASE;")
    numeric=next(line for line in near.splitlines() if "sub [plus minus]' [" in line and 'ignore' not in line)
    reverse=numeric.replace("sub [plus minus]'", "sub @VELIOO_LOWER [plus.case minus.case]'")
    reverse=reverse.replace('by [plus.case minus.case];','by [plus minus];')
    text=text.replace('  lookup timeColon {',
                      '  lookup veliooMarkedCases {\n    lookupflag IgnoreMarks;\n'+'\n'.join(marked)+
                      '\n  } veliooMarkedCases;\n  lookup veliooMarkedBrackets {\n    lookupflag IgnoreMarks;\n'+
                      '\n'.join(close)+'\n  } veliooMarkedBrackets;\n  lookup veliooLowerOperators {\n'+
                      '    lookupflag IgnoreMarks;\n'+reverse+'\n  } veliooLowerOperators;\n  lookup timeColon {')
    text=text.replace('sub a by a.1;', 'sub a by a.1;\n  sub uni0430 by '+ALT+';')
    compose='\n'.join('  sub '+name(b)+' '+m+' by '+name(c)+';' for b,m,c in
                      [('Е','dieresiscomb','Ё'),('е','dieresiscomb','ё'),('И','brevecomb','Й'),('и','brevecomb','й'),
                       ('І','dieresiscomb','Ї'),('і','dieresiscomb','ї'),('У','brevecomb','Ў'),('у','brevecomb','ў')])
    compact="\n  sub ["+" ".join(map(name,COMPACT_BASES))+f"] acutecomb' by {STRESS};"
    return text.replace('feature ccmp {','feature ccmp {\n'+compose+compact)

def display_dash_spacing(opsz,weight):
    # The heaviest, sharpest Display crossbar of т can meet a
    # zero-sidebearing dash after quadratic conversion and interpolation.
    advance=round(72*max(0,opsz-20)/12*max(0,weight-580)/320)
    if not advance:
        return {}
    te=name('т')
    return {pair:advance for dash in ['endash','emdash'] for pair in [(dash,te),(te,dash)]}


def spacing(f,writer,opsz,additions):
    groups={k:list(v) for k,v in f.groups.items()}
    for ch in CYRILLIC:
        proxy=EDGES.get(ch)
        for side in (1,2):
            # kern1 groups the right edge of the left glyph, kern2 the left edge.
            base=SHARED.get(ch) or (proxy[1 if side==1 else 0] if proxy else None)
            for group,members in f.groups.items():
                if group.startswith(f'public.kern{side}.') and base in members:
                    groups[group].append(name(ch))
                    if ch=='а':
                        groups[group].append(ALT)
                    break
    k=dict(f.kerning)
    maps=[{g:cls for cls,members in groups.items() if cls.startswith(f'public.kern{i}.') for g in members}
          for i in (1,2)]
    factor=(1+.13*(max(14,opsz)-14)/18)
    for pair,value in SPECIAL.items():
        k[name(pair[0]),name(pair[1])]=round(value*factor)
    originals=dict(f.kerning)
    glyphs=ChainMap({g.name:g for g in additions},f.layers.defaultLayer)
    aliases={name(ch):base for ch,base in SHARED.items()}
    current={name(ch) for ch in CYRILLIC}|{ALT}
    neighbours=current|{g.name for g in f.layers.defaultLayer if any(
        0x21<=cp<=0x024f or 0x2000<=cp<=0x22ff for cp in g.unicodes)}
    profiles={g:edge_profile(glyphs,g) for g in sorted(neighbours)}
    bounds={g:(min(row[0] for row in profile.values()),max(row[1] for row in profile.values()))
            for g,profile in profiles.items() if profile}
    def kern(pair,values):
        return lookupKerningValue(pair,values,groups,glyphToFirstGroup=maps[0],glyphToSecondGroup=maps[1])
    for left in sorted(bounds):
        for right in sorted(bounds.keys() if left in current else bounds.keys()&current):
            pair=left,right
            adjustment=kern(pair,k)
            if pair not in k:
                # Carry over individual Latin exceptions in addition to class pairs.
                mapped=aliases.get(left,left),aliases.get(right,right)
                if mapped!=pair and mapped[0] not in current and mapped[1] not in current:
                    adjustment=kern(mapped,originals)
            width=glyphs[left].width
            if width+adjustment+bounds[right][0]-bounds[left][1]<64:
                gap=clearance(profiles[left],profiles[right],width+adjustment)
                if gap<64:
                    adjustment+=ceil(64-gap)
            if adjustment!=kern(pair,k):
                k[pair]=adjustment
    for pair,padding in display_dash_spacing(opsz,f.info.openTypeOS2WeightClass).items():
        k[pair]=max(padding,kern(pair,k))
    writer.writeGroups(groups)
    writer.writeKerning(k)

def make_ufo(src,dst):
    f=ufoLib2.Font.open(src)
    match=re.search(r'opsz(\d+)-wght(\d+)-ROND(\d+)',src.stem)
    loc=list(map(int,match.groups())) if match else [14,f.info.openTypeOS2WeightClass,50]
    writer=UFOWriter(dst,formatVersion=3)
    for layer in f.layers:
        sparse=not layer.default
        rond=int(layer.name.split()[-1]) if sparse else loc[2]
        design=Drawing(f,*loc[:2],rond)
        gs=writer.getGlyphSet(layerName=layer.name,defaultLayer=not sparse)
        additions=shapes(design)
        if not sparse:
            spacing(f,writer,loc[0],additions)
        for g in additions:
            # Component references are resolved in the default layer. Sparse
            # layers contribute only independently drawn outlines at heavy joins.
            if sparse and (g.components or g.name in {DOTS,STRESS}):
                continue
            # CFF renderers may use even-odd fill. Union the intersecting strokes
            # in each independent static drawing, retaining all Latin outlines.
            if not match and g.contours:
                contours=list(g.contours)
                g.clearContours()
                union(contours,g.getPointPen())
            gs.writeGlyph(g.name,g,g.drawPoints)
        gs.writeContents()
    writer.writeFeatures(features(f.features.text))
    lib=dict(f.lib)
    new_names=[name(ch) for ch in CYRILLIC]+[ALT,DOTS,STRESS]
    lib['public.openTypeCategories']={**lib['public.openTypeCategories'],**dict.fromkeys(new_names,'base'),STRESS:'mark'}
    lib['public.glyphOrder']=[*lib['public.glyphOrder'],*new_names]
    writer.writeLib(lib)
    info_path=dst/'fontinfo.plist'
    info=plistlib.loads((src/'fontinfo.plist').read_bytes())
    for field,value in list(info.items()):
        if isinstance(value,str) and 'Allo' in value:
            info[field]=value.replace('Allo','Velioo')
    info['openTypeNameDescription']='Velioo. Russian extension of Allo v1.0.3 by Josh Puckett. Cyrillic drawings developed using Inter outlines.'
    info['openTypeOS2UnicodeRanges']=sorted((set(info['openTypeOS2UnicodeRanges'])|{9})-{7,11,30,34,57,62,64,69})
    info['openTypeOS2CodePageRanges']=[bit for bit in info['openTypeOS2CodePageRanges'] if bit!=3]
    info['openTypeOS2WinAscent']=WIN_ASCENT
    info['openTypeOS2WinDescent']=WIN_DESCENT
    info['versionMinor']=4
    info['openTypeOS2VendorID']='VLIO'
    info['openTypeNameManufacturer']='Velioo project'
    info.pop('openTypeNameManufacturerURL',None)
    info_path.write_bytes(plistlib.dumps(info))
    writer.close()

def regenerate(src,dst):
    if not dst.exists():
        staged=dst.with_name(src.name)
        if staged.exists():
            staged.rename(dst)
        else:
            shutil.copytree(src,dst)
    make_ufo(src,dst)
    return dst.name


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--upstream',type=Path,default=ROOT/'upstream')
    p.add_argument('--match',help='Only regenerate UFO names containing this text')
    p.add_argument('--jobs',type=int,default=1,help='Number of independent UFO workers')
    args=p.parse_args()
    source=args.upstream/'sources'
    dest=ROOT/'sources'
    sources=[src for src in sorted(source.glob('*/*.ufo')) if not args.match or args.match in src.stem]
    targets=[dest/src.parent.name/src.name.replace('Allo','Velioo') for src in sources]
    if args.jobs>1:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for result in pool.map(regenerate,sources,targets):
                print(result,flush=True)
    else:
        for src,dst in zip(sources,targets):
            print(regenerate(src,dst),flush=True)
    (dest/'Velioo.designspace').write_text((source/'Allo.designspace').read_text().replace('Allo','Velioo'),encoding='utf-8')
    (dest/'Allo.designspace').unlink(missing_ok=True)

if __name__=='__main__':
    main()
