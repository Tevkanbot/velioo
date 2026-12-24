from pathlib import Path
import ufoLib2
from PIL import Image, ImageFont, ImageDraw
from ufo2ft import compileOTF
from drawing import Drawing, PILOT, SHARED, ROOT

def main():
    img=Image.new('RGB',(1440,730),'#fcfaf4')
    canvas=ImageDraw.Draw(img)
    for row,(style,weight) in enumerate([('Regular',400),('Black',900),('Oblique',400)]):
        f=ufoLib2.Font.open(ROOT/f'upstream/sources/static/Allo-{style}.ufo')
        design=Drawing(f,14,weight,50)
        for char in dict.fromkeys(PILOT+''.join(SHARED)):
            f.addGlyph(design.glyph(char))
        path=ROOT/f'proofs/pilot-{style}.otf'
        compileOTF(f,useProductionNames=False,removeOverlaps=False).save(path)
        for y,size,line in [(4,57,PILOT),(92,34,'ЖАЖДА   ЛОЖА   ФАРА   ЦЕХ   ЩЕКА   СЪЁМКА   СЫРОК'),
                            (148,20,'Юра / Кожа    Жара, кожа, роса.    Дело / Delo    Щёка / Face    Лодка / Lake'),
                            (183,14,'Лада села у лодок. Лёша'.replace('Лёша','Юра')+' сел у соседа.   Local / Лада')]:
            # Proof text uses the pilot plus reusable Latin constructions.
            canvas.text((35,row*239+y),line,font=ImageFont.truetype(str(path),size),fill='#172a2b')
        canvas.line((35,row*239+220,1405,row*239+220),fill='#a4aaa0')
    img.save(ROOT/'proofs/pilot.png')

if __name__=='__main__':
    main()
