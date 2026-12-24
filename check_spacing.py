"""Sweep real labels and mixed-alphabet pairs, including ink below baseline."""
from itertools import product
from string import ascii_letters, digits
from drawing import CYRILLIC, ROOT
from spacing import BOTTOM, TOP, STEP, clearance, edge_profile
from verify import TTFont, buffer_font, shape

WORDS=('Тихая гавань Жёлтый лёд щука дышит Лёд уходит Дядя Фёдор Съёмка Объём Язык '
       'Счёт готов отражения жёлтых окон начинался лес узкой полосой запомнить '
       'Шрифт Насыщенность Настройки Подключение Дождь Щёки Фьорд Жужжи Юлия '
       'подъезд объявление тяжёлый маленький Интерфейс Кабинет Календарь Государство '
       'КЛЮЧ СЧЁТ ПОДЪЁМ ДЖАЗ ЖАЖДА ДЕЛО ТЕКСТ ЩУКА ФОКУС '
       'Тёмная Гёте Блок БЛОК Київ Ґанок Мінск Ўсход Әлия Төле Биік Құжат').split()
LABELS=('Тёмный режим','Блок рекламы','Доставка в Київ','Мінск: запыты','Әлия, Құжаттар',
        'Версия 2.12','Обновить PDF','Бренд / Brand','ГА · Гёте · Блок','Заказ № 141 — 12 500 ₽',
        'Ё́лка / Ї́сти','(А́А) → (АА)','Фёдор шёл вдоль фьорда и щурился на солнце.')
GRID=list(product([100,550,900],[9,20,32],[0,50,100]))+[(400,14,50),(400,32,100),
      (700,14,50),(800,14,50),(900,14,50),(750,24,80),(780,14,10),(800,32,30)]


def pair_gaps(font,loc):
    cmap=font.getBestCmap()
    hb=buffer_font(font)
    hb.set_variations(loc)
    glyphs=font.getGlyphSet(location=loc)
    cyr={c for c in CYRILLIC if ord(c) in cmap}
    related=cyr|set(ascii_letters+digits+'«»„“”–—−+()[]:.,/₽№Të')
    known={c for c in related if ord(c) in cmap}
    profiles={name:edge_profile(glyphs,name) for name in {cmap[ord(c)] for c in known}}
    results={}
    for l,r in product(sorted(known),repeat=2):
        if l not in cyr and r not in cyr:
            continue
        run=shape(hb,font,l+r)
        if len(run)!=2:
            continue
        left,right=run
        for item in run:
            if item[0] not in profiles:
                profiles[item[0]]=edge_profile(glyphs,item[0])
        gap=clearance(profiles[left[0]],profiles[right[0]],left[1]+right[3]-left[3])
        if gap!=float('inf'):
            results[l+r]=round(gap,1)
    return results


def assert_clearances(path, locations, minimum=0):
    font=TTFont(path)
    rows=[]
    for loc in locations:
        gaps=pair_gaps(font,loc)
        worst=min(gaps,key=gaps.get)
        failing=sorted(((pair,gap) for pair,gap in gaps.items() if gap<=minimum),key=lambda x:x[1])
        if failing:
            raise AssertionError(f'{path.name} {loc}: {len(failing)} close/colliding pairs: {failing[:15]}')
        check_labels(font,loc,minimum)
        rows.append({**loc,'minGap':gaps[worst],'pair':worst,'pairs':len(gaps)})
    return rows


def check_labels(font,loc,minimum):
    cmap=font.getBestCmap()
    hb=buffer_font(font)
    hb.set_variations(loc)
    glyphs=font.getGlyphSet(location=loc)
    profiles={}
    for text in [*WORDS,*LABELS]:
        if not all(ord(c) in cmap for c in text):
            raise AssertionError(f'Incomplete coverage for {text!r}')
        for script in [None,'Cyrl']:
            shaped=shape(hb,font,text,script=script)
            previous=None
            x=0
            for name,advance,_,offset,_ in shaped:
                if advance==0:
                    continue
                if name not in profiles:
                    profiles[name]=edge_profile(glyphs,name)
                profile=profiles[name]
                if previous and profile:
                    old,origin=previous
                    gap=clearance(old,profile,x+offset-origin)
                    if gap<=minimum:
                        raise AssertionError(f'{loc} {text!r}: {gap:.1f} clearance, {script or "auto"}')
                previous=(profile,x+offset) if profile else None
                x+=advance


if __name__=='__main__':
    path=ROOT/'fonts/variable/VeliooVariable.ttf'
    for w,o,r in GRID:
        location=dict(wght=w,opsz=o,ROND=r)
        print(assert_clearances(path,[location])[0],flush=True)
