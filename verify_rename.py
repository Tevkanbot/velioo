"""Check that a renamed build preserves all binary layout and outline data."""
import argparse
import hashlib
import json
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent


def renamed(name):
    return name.replace('Ladoga', 'Velioo').replace('ladoga', 'velioo')


def check(previous):
    results = []
    for path in sorted((ROOT / 'fonts').rglob('*')):
        if path.suffix not in {'.ttf', '.otf', '.woff2'}:
            continue
        relative = path.relative_to(ROOT).as_posix()
        old_path = previous / relative.replace('Velioo', 'Ladoga')
        with TTFont(old_path) as old, TTFont(path) as new:
            assert new.getGlyphOrder() == [renamed(g) for g in old.getGlyphOrder()], relative
            assert new.getBestCmap() == {cp: renamed(g) for cp, g in old.getBestCmap().items()}, relative
            assert set(old.keys()) == set(new.keys()), relative
            for tag in old.keys():
                if tag in {'GlyphOrder', 'name', 'head', 'post', 'OS/2', 'CFF '}:
                    continue
                assert old.getTableData(tag) == new.getTableData(tag), (relative, tag)
            assert new['OS/2'].achVendID == 'VLIO', relative
            old['OS/2'].achVendID = new['OS/2'].achVendID
            assert old.getTableData('OS/2') == new.getTableData('OS/2'), relative
            assert new['name'].getDebugName(0) == old['name'].getDebugName(0), relative
            for record in new['name'].names:
                assert 'ladoga' not in record.toUnicode().lower(), (relative, record.nameID)
            assert 'Velioo' in new['name'].getDebugName(1), relative
            if 'CFF ' in new:
                assert all('Velioo' in name for name in new['CFF '].cff.fontNames), relative
                old_set, new_set = old.getGlyphSet(), new.getGlyphSet()
                for g in old.getGlyphOrder():
                    before = DecomposingRecordingPen(old_set)
                    old_set[g].draw(before)
                    after = DecomposingRecordingPen(new_set)
                    new_set[renamed(g)].draw(after)
                    assert before.value == after.value, (relative, g)
            results.append({'file': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                            'previousSha256': hashlib.sha256(old_path.read_bytes()).hexdigest()})
            print(relative, flush=True)
    assert len(results) == 44, len(results)
    print('All 44 files: equivalent layout, variable data, metrics and outlines; new names and vendor ID.', flush=True)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    results = check(args.previous)
    if args.report:
        args.report.write_text(json.dumps(results, indent=2) + '\n', encoding='utf8')
