"""Record input identity and compare an independent second run file by file."""
import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from drawing import ALPHABET,CYRILLIC,PILOT,name
ROOT=Path(__file__).resolve().parent
ALLO='60992c5e12a4ad5cad41c54cd8dba370163a4828'
INTER='353b61b9f4430d5f420d56605a6e7993e0941470'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def compatible_sources():
    ds=DesignSpaceDocument.fromfile(ROOT/'sources/Velioo.designspace')
    baseline={}
    for s in sorted(ds.sources,key=lambda s:bool(s.layerName)):
        f=ufoLib2.Font.open(s.path)
        layer=f.layers[s.layerName] if s.layerName else f.layers.defaultLayer
        for n in [name(c) for c in CYRILLIC]+['uni0430.ss01','acutecomb.velioo','dieresis.velioo']:
            if s.layerName and n not in layer:continue
            g=layer[n]
            topology=([c.baseGlyph for c in g.components],[[p.type for p in contour] for contour in g.contours])
            assert topology==baseline.setdefault(n,topology),(s.name,n)
        f.close()
    return [sum(not s.layerName for s in ds.sources),sum(bool(s.layerName) for s in ds.sources)]
def check_axes():
    f=TTFont(ROOT/'fonts/variable/VeliooVariable.ttf')
    cm=f.getBestCmap()
    def record(gs,c):
        p=DecomposingRecordingPen(gs)
        gs[cm[ord(c)]].draw(p)
        return p.value
    small=f.getGlyphSet(location={'opsz':9});text=f.getGlyphSet(location={'opsz':14})
    for c in CYRILLIC:
        assert abs((small[cm[ord(c)]].width-text[cm[ord(c)]].width)-34)<.01,c
    for axis,minimum,maximum,chars in [('wght',100,900,CYRILLIC),('ROND',0,100,PILOT),('opsz',14,32,PILOT)]:
        lo=f.getGlyphSet(location={axis:minimum});hi=f.getGlyphSet(location={axis:maximum})
        for c in chars:assert record(lo,c)!=record(hi,c),(axis,c)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('repeat',type=Path,help='Second build directory')
    p.add_argument('--upstream',type=Path,default=ROOT/'upstream')
    a=p.parse_args()
    commit=subprocess.check_output(['git','-C',a.upstream,'rev-parse','HEAD'],text=True).strip()
    assert commit==ALLO
    report=json.loads((ROOT/'demo/report.json').read_text(encoding='utf8'))
    evidence={}
    for f in report['files']:
        actual=digest(ROOT/f['relative'])
        other=digest(a.repeat/f['relative'])
        assert actual==other==f['sha256'],(f['file'],actual,other)
        evidence[f['relative']]=actual
    for relative in ['fonts/ui/VeliooUI.woff2','velioo-ui.css',*(
            f"fonts/office/{f['file']}" for f in report['office'])]:
        actual=digest(ROOT/relative)
        assert digest(a.repeat/relative)==actual,relative
        evidence[relative]=actual
    assert len(evidence)==45
    masters,sparse=compatible_sources()
    check_axes()
    data={'base':{'repository':'https://github.com/joshpuckett/allo','tag':'v1.0.3','commit':commit,
                  'build':'python build.py','buildPySha256':digest(a.upstream/'build.py'),
                  'referenceFiles':{f['relative'].replace('Velioo','Allo'):f['refSha256'] for f in report['files']}},
          'additionalOutlines':{'repository':'https://github.com/rsms/inter','commit':INTER,
                              'files':{p.name:digest(p) for p in sorted((ROOT/'references').iterdir()) if p.is_file()}},
          'designspace':{'masters':masters,'sparseLayers':sparse,'compatible':True},
          'rebuild':{'platform':platform.platform(),'python':platform.python_version(),'PYTHONHASHSEED':'0',
                     'sourceDateEpoch':json.loads((ROOT/'release.json').read_text())['sourceDateEpoch'],
                     'identicalFiles':evidence}}
    (ROOT/'PROVENANCE.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    msg='Две сборки в разные каталоги дали одинаковые SHA-256 у 44 шрифтовых файлов и CSS комплекта UI.'
    if msg not in report['summary']:report['summary'].append(msg)
    msg2=f'Сверена структура точек и компонентов в {masters} мастерах и {sparse} дополнительных слоях. У всех {len(CYRILLIC)} букв проверены вес и прибавка ширины 34 единицы при opsz 9. У 22 пробных букв проверены контуры по ROND и opsz.'
    if msg2 not in report['summary']:report['summary'].append(msg2)
    (ROOT/'demo/report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(msg)
if __name__=='__main__':main()
