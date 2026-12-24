"""Write a deterministic source + binaries + specimen archive."""
import os
import tempfile
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
FILES=('README.md','ACCEPTANCE.md','OFL.txt','LICENSE.txt','release.json','requirements.txt','requirements-qa.txt',
       'build.py','rebuild.cmd','prepare.py','drawing.py','pilot.py','verify.py','verify_rename.py','check_spacing.py',
       'check_browser.py','check_offline.py','serve.py','start.cmd','package_release.py','audit_release.py',
       'integration.py','spacing.py','export_specimen.py','export_outline.py',
       'velioo.css','velioo-ui.css','Velioo.html','PROVENANCE.json',
       'proofs/pilot.png','proofs/reading.png','proofs/matrix.png','proofs/obliques.png','proofs/demo-desktop.png',
       'proofs/demo-mobile.png','proofs/products.png','proofs/products.pdf','proofs/outline.svg')
DIRS=('sources','fonts','demo','references')

def package():
    files=[ROOT/f for f in FILES]
    for folder in DIRS:
        files.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    fd,tmp=tempfile.mkstemp(dir=ROOT,prefix='Velioo-',suffix='.partial')
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            for p in sorted(files):
                item=zipfile.ZipInfo('Velioo-RU/'+p.relative_to(ROOT).as_posix(),(2026,11,19,0,0,0))
                item.compress_type=zipfile.ZIP_DEFLATED
                item.external_attr=0o644<<16
                z.writestr(item,p.read_bytes())
        output=ROOT/'Velioo-RU.zip'
        os.replace(tmp,output)
        return output
    finally:
        Path(tmp).unlink(missing_ok=True)
if __name__=='__main__':print(package())
