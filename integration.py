"""Build the first-screen family and its opt-in CSS integration profiles."""
from itertools import groupby
from fontTools import subset
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges

UI_LANGUAGES=('ru','uk','be','kk')
UI_WEIGHT=(400,700)


def unicode_range(codepoints):
    runs=[]
    for _,points in groupby(enumerate(sorted(codepoints)),lambda row:row[1]-row[0]):
        values=[point for _,point in points]
        first,last=values[0],values[-1]
        runs.append(f'U+{first:04X}' if first==last else f'U+{first:04X}-{last:04X}')
    return ', '.join(runs)


def update_names(font):
    names=font['name']
    for record in names.names:
        text=record.toUnicode()
        if record.nameID in {1,3,4,6,16,21,25}:
            record.string=text.replace('VeliooVariable','VeliooUI').replace('Velioo Variable','Velioo UI')


def build_ui(variable, output):
    # Keep frontend Latin and Cyrillic in one face. Script-split fonts would
    # lose shaping across runs in mixed tokens (currency, punctuation, marks).
    font=instantiateVariableFont(variable,{'wght':UI_WEIGHT,'opsz':14,'ROND':50})
    options=subset.Options(layout_features=['*'],layout_scripts=['*'],name_IDs=['*'],
                           name_languages=['*'],glyph_names=True)
    pruning=subset.Subsetter(options)
    pruning.populate(unicodes=[cp for cp in font.getBestCmap() if cp<0xE000])
    for name in font.getGlyphOrder():
        font['gvar'].variations.setdefault(name,[])
    pruning.subset(font)
    update_names(font)
    os2=font['OS/2']
    covered=font.getBestCmap()
    os2.setUnicodeRanges(intersectUnicodeRanges(covered))
    font.flavor='woff2'
    path=output/'fonts/ui/VeliooUI.woff2'
    path.parent.mkdir(parents=True,exist_ok=True)
    font.save(path)

    ranges=unicode_range(covered)
    # Calibrated against Arial in Windows Edge using mixed product labels.
    # Platforms without Arial fall through to their system fonts.
    scale=1.04
    em=font['head'].unitsPerEm
    fallback_ascender=os2.sTypoAscender/em/scale*100
    fallback_descender=-os2.sTypoDescender/em/scale*100
    css=f'''@font-face {{
  font-family: "Velioo UI";
  src: url("./fonts/ui/VeliooUI.woff2") format("woff2");
  font-style: normal;
  font-weight: {UI_WEIGHT[0]} {UI_WEIGHT[1]};
  font-display: swap;
  unicode-range: {ranges};
}}
@font-face {{
  font-family: "Velioo UI fallback";
  src: local("Arial");
  font-weight: 400;
  size-adjust: {scale:.0%};
  ascent-override: {fallback_ascender:.3f}%;
  descent-override: {fallback_descender:.3f}%;
  line-gap-override: 0%;
  unicode-range: {ranges};
}}
@font-face {{
  font-family: "Velioo UI fallback";
  src: local("Arial Bold");
  font-weight: 500 700;
  size-adjust: {scale:.0%};
  ascent-override: {fallback_ascender:.3f}%;
  descent-override: {fallback_descender:.3f}%;
  line-gap-override: 0%;
  unicode-range: {ranges};
}}
.velioo-ui {{
  font-family: "Velioo UI", "Velioo UI fallback", "Noto Sans", system-ui, sans-serif;
  font-synthesis: none;
  font-optical-sizing: none;
  line-height: 1.45;
}}
.velioo-literal {{ font-feature-settings: "calt" 0, "liga" 0; }}
.velioo-id {{ font-feature-settings: "ss02" 1, "zero" 1, "calt" 0, "liga" 0; }}
'''
    locale_stacks={
        'ru,uk,be,kk,en':'"Velioo UI", "Velioo UI fallback", "Noto Sans", system-ui, sans-serif',
        'bg,sr,mk,el':'"Noto Sans", system-ui, sans-serif',
        'ar':'"Noto Sans Arabic", "Segoe UI", sans-serif',
        'he':'"Noto Sans Hebrew", "Segoe UI", sans-serif',
        'hi':'"Noto Sans Devanagari", "Nirmala UI", sans-serif',
        'ja':'"Noto Sans CJK JP", "Yu Gothic", sans-serif',
        'ko':'"Noto Sans CJK KR", "Malgun Gothic", sans-serif',
        'zh':'"Noto Sans CJK SC", "Microsoft YaHei", sans-serif',
        'zh-Hant,zh-TW,zh-HK':'"Noto Sans CJK TC", "Microsoft JhengHei", sans-serif',
    }
    for locale,stack in locale_stacks.items():
        lang=':is('+', '.join(':lang('+tag+')' for tag in locale.split(','))+')'
        css+=f'.velioo-ui{lang}, .velioo-ui [lang]{lang} {{ font-family: {stack}; }}\n'
    (output/'velioo-ui.css').write_text(css,encoding='utf-8')
    return path
