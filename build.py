#!/usr/bin/env python3
"""Compile Velioo from its editable, finished UFO masters. No drawing tools required."""
import sys
import os
import subprocess
if __name__ == '__main__' and os.environ.get('PYTHONHASHSEED') != '0':
    os.environ['PYTHONHASHSEED']='0'
    sys.exit(subprocess.call([sys.executable, *sys.argv]))

import hashlib
import argparse
import json
import os
from pathlib import Path
import time
import zipfile

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / 'release.json').read_text())
os.environ.setdefault('SOURCE_DATE_EPOCH', str(CONFIG['sourceDateEpoch']))
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from ufo2ft import compileOTF, compileTTF, compileVariableTTF
import ufoLib2


def save(font, path, web_dir):
    path.parent.mkdir(parents=True, exist_ok=True)
    font.save(path)
    font.flavor = 'woff2'
    web = web_dir / (path.stem + '.woff2')
    web.parent.mkdir(parents=True, exist_ok=True)
    font.save(web)
    return [path, web]


def friendly_web(variable, web_dir):
    """The lighter web font (Josh, 2026-11-14): the variable font with roundness fixed at Friendly (50), keeping
    optical size and weight; about half the size. Its own family, "Velioo Variable Friendly", so it never stands in
    for the full font. Web only (fonts/webfonts/VeliooVariableFriendly.woff2)."""
    from fontTools.varLib.instancer import instantiateVariableFont
    font = instantiateVariableFont(variable, {'ROND': 50})
    for record in font['name'].names:
        text = record.toUnicode()
        new = text.replace('VeliooVariable', 'VeliooVariableFriendly').replace('Velioo Variable', 'Velioo Variable Friendly')
        if new != text:
            record.string = new
    font.flavor = 'woff2'
    web = web_dir / 'VeliooVariableFriendly.woff2'
    font.save(web)
    return web


def drop_unreachable(tt):
    """Take out of a compiled font the glyphs nothing can reach: no character, no GSUB rule makes them,
    and no glyph that is reached uses them as a component (a CFF font has none: they're decomposed).
    They stay in the sources (the parts glyphs are built from, a duplicate ○). The font's subsetter
    does it, keeping every character, feature, name and table, and every master's deltas with their
    glyphs. The authoring build has the same function. Returns the names taken out."""
    from fontTools import subset
    options = subset.Options(
        layout_features=["*"], layout_scripts=["*"], name_IDs=["*"], name_languages=["*"], name_legacy=True,
        glyph_names=True, legacy_cmap=True, symbol_cmap=True, notdef_glyph=True, notdef_outline=True,
        hinting=True, drop_tables=[], passthrough_tables=True, prune_unicode_ranges=False,
        prune_codepage_ranges=False, recalc_bounds=False, recalc_timestamp=False, recalc_average_width=False,
        recalc_max_context=False)
    before = tt.getGlyphOrder()
    if "gvar" in tt:
        for name in before:
            tt["gvar"].variations.setdefault(name, [])
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=tt.getBestCmap())
    subsetter.subset(tt)
    kept = set(tt.getGlyphOrder())
    return [name for name in before if name not in kept]


WIN_PAST = ("circumflexacutecomb.cn", "circumflexgravecomb.cn", "circumflexhookcomb.cn", "circumflextildecomb.cn",
            "breveacutecomb.cn", "brevegravecomb.cn", "brevetildecomb.cn", "brevecomb_hookabovecomb", "dotbelow", "dotbelowcomb",
            "cedillacomb")
WIN_PAST_LIMIT = (2300, 560)


def check_win(fonts, win):
    """Every glyph in these fonts (UFOs, every layer) inside the Windows ascent and descent `win`, which all
    seven fonts share (so old Windows apps space them alike); raises if one would be cut off. Raise
    openTypeOS2WinAscent/Descent in every source then."""
    import math
    past_names = set(WIN_PAST)
    for f in fonts:
        for layer in f.layers:
            for g in layer:
                if any(c.baseGlyph in WIN_PAST for c in g.components): past_names.add(g.name)
    reach = {False: [0, 0], True: [0, 0]}
    for f in fonts:
        for layer in f.layers:
            for g in layer:
                past = g.name in past_names
                pen = BoundsPen(layer)
                g.draw(pen)
                if pen.bounds:
                    r = reach[past]
                    r[0], r[1] = max(r[0], math.ceil(pen.bounds[3])), max(r[1], math.ceil(-pen.bounds[1]))
    (hi, lo), (phi, plo) = reach[False], reach[True]
    if hi > win[0] or lo > win[1]:
        raise ValueError(f'glyphs reach {hi}/{lo} (ascent/descent), past the Windows metrics {win}')
    if phi > WIN_PAST_LIMIT[0] or plo > WIN_PAST_LIMIT[1]:
        raise ValueError(f'stacked accents or the dot below reach {phi}/{plo}, past WIN_PAST_LIMIT {WIN_PAST_LIMIT}')


def _crossings(glyphs, name, at, vertical=False):
    """Where the line y = at (vertical: x = at) crosses the glyph's outline, in order along it."""
    from fontTools.misc.bezierTools import calcCubicParameters, solveCubic
    pen = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(pen)
    k = 0 if vertical else 1
    hits, start, last = [], None, None
    for op, pts in pen.value:
        if op == "moveTo":
            start = last = pts[0]
            continue
        if op in ("closePath", "endPath"):
            pts = (start,)
        if op != "curveTo":
            (x0, y0), (x1, y1) = last, pts[-1]
            pts = ((x0 + (x1 - x0) / 3, y0 + (y1 - y0) / 3), (x0 + 2 * (x1 - x0) / 3, y0 + 2 * (y1 - y0) / 3), pts[-1])
        a, b, c, d = calcCubicParameters(last, *pts)
        for t in solveCubic(a[k], b[k], c[k], d[k] - at):
            if 0 <= t < 1:
                hits.append(((a[1 - k] * t + b[1 - k]) * t + c[1 - k]) * t + d[1 - k])
        last = pts[-1]
    return sorted(hits)


def hint_values(fonts):
    """PostScript hinting values for the static CFF fonts, measured from the uprights (TTFonts, keyed by
    weight name): one set of alignment zones for the whole family, so the weights align together, and
    each weight's stems. Returns {weight name: Private dict values}."""
    zones = None
    stems = {}
    for name, tt in fonts.items():
        glyphs = tt.getGlyphSet()

        def box(g):
            pen = BoundsPen(glyphs)
            glyphs[g].draw(pen)
            return pen.bounds

        low = lambda names: min(box(g)[1] for g in names)
        high = lambda names: max(box(g)[3] for g in names)
        over = -low("o O zero e s c".split())
        xh, cap = box("x")[3], min(box(g)[3] for g in ("H", "one"))
        asc = min(box(g)[3] for g in "b d h k l".split())
        here = [(-over, 0), (xh, high("o e s c".split())), (cap, high(["O", "zero"])),
                (asc, asc + over),
                (low(["g", "j"]), max(box(g)[1] for g in "p q y".split()))]
        zones = here if zones is None else [(min(a, c), max(b, d)) for (a, b), (c, d) in zip(zones, here)]
        n = _crossings(glyphs, "n", xh / 2)
        h = _crossings(glyphs, "H", cap / 4)
        o = _crossings(glyphs, "o", sum(box("o")[::2]) / 2, vertical=True)
        bar = _crossings(glyphs, "H", sum(box("H")[::2]) / 2, vertical=True)
        lower_v, upper_v, lower_h, upper_h = (round(s[1] - s[0]) for s in (n, h, o, bar))
        stems[name] = {"StdVW": lower_v, "StdHW": lower_h,
                       "StemSnapV": sorted({lower_v, upper_v}), "StemSnapH": sorted({lower_h, upper_h})}
    zones = [(round(a), round(b)) for a, b in zones]
    blues, other = sorted(zones[:4]), zones[4:]
    edges = [v for zone in blues for v in zone]
    assert edges == sorted(edges) and len(set(edges)) == len(edges), ("overlapping zones", blues)
    blues, other = [v for zone in blues for v in zone], [v for zone in other for v in zone]
    scale = round(0.75 / max(b - a for a, b in zones), 6)
    return {name: {"BlueValues": blues, "OtherBlues": other, "BlueScale": scale} | s for name, s in stems.items()}


def hint_otfs(pairs):
    """Autohint the static CFF fonts in place (AFDKO's otfautohint), so stems snap to whole pixels
    where a rasteriser uses hints (Windows, FreeType); macOS ignores them. `pairs`: {weight name:
    (upright path, oblique path)}. First each Private dict gets hint_values' zones and stems; an
    oblique takes its upright's (slanting keeps heights and the horizontal widths of stems). Then
    otfautohint writes stems and hint masks, and the font is subroutinized again (otfautohint
    leaves every charstring flat, about twice the size). Outlines are untouched."""
    import cffsubr
    from afdko.otfautohint.__main__ import main as otfautohint
    values = hint_values({name: TTFont(upright) for name, (upright, _) in pairs.items()})
    for name, paths in pairs.items():
        for path in paths:
            tt = TTFont(path)
            private = tt["CFF "].cff.topDictIndex[0].Private
            for key, value in values[name].items():
                setattr(private, key, value)
            tt.save(path)
            if otfautohint([str(path), "--ignore-fontinfo", "--traceback", "-p", "1"]):
                raise RuntimeError(f"otfautohint failed on {path}")
            tt = TTFont(path)
            cffsubr.subroutinize(tt)
            tt.save(path)


def exact_small(tt, d):
    """The optical axis's small end is the text size with every glyph moved d units each side (release.json
    "smallShift"). Compiling leaves rounding noise in the tuples below the text size; this replaces them with
    the exact move: each point of a glyph with an advance d across, its advance 2d wider, composites' offsets
    so each part lands with its glyph (zero-width marks stay). Edited in place."""
    from fontTools.misc.roundTools import otRound
    from fontTools.ttLib.tables.TupleVariation import TupleVariation
    glyf, gvar, metrics = tt['glyf'], tt['gvar'], tt['hmtx'].metrics
    moves = {name: (d if metrics[name][0] else 0) for name in tt.getGlyphOrder()}
    for name in tt.getGlyphOrder():
        kept = [v for v in gvar.variations.get(name, []) if v.axes.get('opsz', (0, 0, 0))[1] >= 0]
        g = glyf[name]
        coords, control = glyf._getCoordinatesAndControls(name, metrics)
        if moves[name] or (g.isComposite() and any(moves[c.glyphName] for c in g.components)):
            dg = moves[name]
            if g.isComposite():
                deltas = []
                for c in g.components:
                    xx, xy = (c.transform[0][0], c.transform[0][1]) if hasattr(c, 'transform') else (1, 0)
                    deltas.append((otRound(dg - xx * moves[c.glyphName]), otRound(-xy * moves[c.glyphName])))
            else:
                deltas = [(dg, 0)] * (len(coords) - 4)
            deltas += [(0, 0), (2 * dg, 0), (0, 0), (0, 0)]
            tv = TupleVariation({'opsz': (-1.0, -1.0, 0.0)}, deltas)
            tv.optimize(coords, control.endPts, isComposite=g.isComposite())
            kept.append(tv)
        if kept:
            gvar.variations[name] = kept
        else:
            gvar.variations.pop(name, None)


SMART_DROPOUT = False


def smooth_unhinted(tt):
    '''The font has no TrueType hints: ask for smoothing at every size (gasp), so Windows doesn't pick a
    mode by size, and turn on smart dropout control (prep), so thin parts don't vanish at small sizes.
    The same tables as gftools fix-nonhinting; maxp's stack depth counts the one value prep pushes at a
    time (the spec counts prep there; fontTools doesn't).'''
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import ttProgram
    tt['gasp'] = newTable('gasp')
    tt['gasp'].gaspRange = {0xFFFF: 15}
    if SMART_DROPOUT:
        tt['prep'] = newTable('prep')
        tt['prep'].program = ttProgram.Program()
        tt['prep'].program.fromBytecode(b'\xb8\x01\xff\x85\xb0\x04\x8d')
        tt['maxp'].maxStackElements = max(tt['maxp'].maxStackElements, 1)


WEIGHT_NAMES = ('Thin', 'ExtraLight', 'Light', 'Regular', 'Medium', 'SemiBold', 'Bold', 'ExtraBold', 'Black')

ZIP_README = '''Velioo — Russian extension of Allo v1.0.3, with additional shapes adapted from Inter.
Variable axes: wght 100–900 (400), opsz 9–32 (14), ROND 0–100 (50).
Friendly fixes ROND at 50. Static fonts: nine uprights and nine separately drawn obliques.
See the full source package for the interactive specimen, documentation and credits. SIL OFL 1.1.
'''


def set_release_metadata(font):
    from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges
    import re
    import unicodedata
    names=font['name']
    postscript=names.getDebugName(6)
    for record in names.names:
        if record.nameID==3:
            record.string=f"VLIO;{postscript};{CONFIG['version']}"
        if record.nameID==5:
            number=re.match(r'Version \d+\.\d+',record.toUnicode()).group(0)
            record.string=f"{number}; Velioo {CONFIG['version']}"
    os2=font['OS/2']
    cmap=font.getBestCmap()
    os2.setUnicodeRanges(intersectUnicodeRanges(cmap))
    # A code-page declaration promises the writing system of that page.
    # Standalone currency and punctuation can still fall through a CSS stack.
    pages=set()
    for index,page in enumerate([1252,1250,1251,1253,1254,1255,1256,1257,1258]):
        chars=bytes(range(256)).decode(f'cp{page}',errors='ignore')
        letters={ord(c) for c in chars if unicodedata.category(c)[0] in 'LM'}
        if letters<=cmap.keys():
            pages.add(index)
    os2.setCodePageRanges(pages)


def add_overlap_flags(font):
    from fontTools.ttLib.tables._g_l_y_f import OVERLAP_COMPOUND, flagOverlapSimple
    from drawing import CYRILLIC
    for cp in map(ord,CYRILLIC):
        glyph=font['glyf'][font.getBestCmap()[cp]]
        if glyph.isComposite():
            glyph.components[0].flags |= OVERLAP_COMPOUND
        elif glyph.numberOfContours:
            glyph.flags[0] |= flagOverlapSimple


def compile_statics(statics, font_dir, web_dir):
    otfs={}
    for stem,ufo in statics.items():
        path=font_dir/'otf'/(stem+'.otf')
        path.parent.mkdir(parents=True,exist_ok=True)
        otf=compileOTF(ufo,removeOverlaps=False,useProductionNames=False)
        drop_unreachable(otf)
        set_release_metadata(otf)
        otf.save(path)
        otfs[stem]=path
    hint_otfs({w:(otfs[f'Velioo-{w}'],otfs['Velioo-'+('' if w=='Regular' else w)+'Oblique'])
               for w in WEIGHT_NAMES})
    files=[]
    for path in otfs.values():
        files+=save(TTFont(path),path,web_dir)
    return files


def compile_office(statics, font_dir):
    """Style-linked TrueType quartet for embedding in desktop documents."""
    office=font_dir/'office'
    office.mkdir(parents=True,exist_ok=True)
    files=[]
    for style in ('Regular','Bold','Oblique','BoldOblique'):
        font=compileTTF(statics['Velioo-'+style],useProductionNames=False,flattenComponents=True)
        names=font['name']
        for record in names.names:
            if record.nameID in {1,4,6,16,18,21,25}:
                text=record.toUnicode()
                record.string=text.replace('Velioo-','VeliooOffice-').replace('Velioo ','Velioo Office ')
                if text=='Velioo':
                    record.string='Velioo Office'
        drop_unreachable(font)
        add_overlap_flags(font)
        smooth_unhinted(font)
        set_release_metadata(font)
        path=office/f'VeliooOffice-{style}.ttf'
        font.save(path)
        files.append(path)
    return files


def archive_release(output, files, character_count):
    hashes={p.relative_to(output).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (output/'fonts/SHA256SUMS').write_text(''.join(f'{digest}  {name}\n' for name,digest in sorted(hashes.items())))
    archive=output/f"Velioo-{CONFIG['version']}.zip"
    date=time.gmtime(int(os.environ['SOURCE_DATE_EPOCH']))[:6]
    entries={path.relative_to(output).as_posix():path.read_bytes() for path in files}
    entries.update({'OFL.txt':(ROOT/'OFL.txt').read_bytes(),
                    'LICENSE.txt':(ROOT/'LICENSE.txt').read_bytes(),
                    'velioo.css':(ROOT/'velioo.css').read_bytes(),
                    'velioo-ui.css':(output/'velioo-ui.css').read_bytes(),
                    'fonts/SHA256SUMS':(output/'fonts/SHA256SUMS').read_bytes()})
    entries['README.txt']=ZIP_README.replace('{version}',CONFIG['version']).replace('{characters}',str(character_count)).encode()
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo('Velioo-'+CONFIG['version']+'/'+name,date)
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16
            z.writestr(info,data)
    print(f'{len(hashes)} font files built; {archive.name}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT)
    output=parser.parse_args().output.resolve()
    font_dir=output/'fonts'
    web_dir=font_dir/'webfonts'
    print('Loading Velioo masters and static UFOs...', flush=True)
    ds = DesignSpaceDocument.fromfile(ROOT / 'sources/Velioo.designspace')
    ds.loadSourceFonts(ufoLib2.Font.open)
    for instance in ds.instances:
        instance.localisedStyleName = {'en': instance.styleName, **instance.localisedStyleName}
    statics = {path.stem: ufoLib2.Font.open(path) for path in sorted((ROOT / 'sources/static').glob('*.ufo'))}
    default = ds.findDefault().font.info
    win = (default.openTypeOS2WinAscent, default.openTypeOS2WinDescent)
    assert all((f.info.openTypeOS2WinAscent, f.info.openTypeOS2WinDescent) == win for f in [s.font for s in ds.sources] + list(statics.values())), 'Windows metrics differ between sources'
    print('Checking vertical bounds...', flush=True)
    check_win([s.font for s in ds.sources] + list(statics.values()), win)
    print('Compiling the variable family...', flush=True)
    variable = compileVariableTTF(ds, useProductionNames=False, flattenComponents=True)
    if CONFIG.get('smallShift'):
        exact_small(variable, CONFIG['smallShift'])
    drop_unreachable(variable)
    smooth_unhinted(variable)
    add_overlap_flags(variable)
    set_release_metadata(variable)
    files = save(variable, font_dir/'variable/VeliooVariable.ttf', web_dir)
    files.append(friendly_web(variable, web_dir))
    print('Compiling and autohinting 18 static faces...', flush=True)
    files += compile_statics(statics,font_dir,web_dir)
    print('Compiling Office and compact UI families...', flush=True)
    files += compile_office(statics,font_dir)
    from integration import build_ui
    files.append(build_ui(variable, output))
    archive_release(output,files,len(variable.getBestCmap()))


if __name__ == '__main__':
    main()
