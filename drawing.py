"""Construct compatible Cyrillic outlines in Allo design coordinates.

The straight and oblique Inter skeletons are separate source drawings. Allo's
own optical masters supply the target width, vertical zones and stem gauge.
"""
from functools import lru_cache
from math import acos, degrees, tan, radians
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.ttLib import TTFont
from ufoLib2.objects import Glyph, Component, Anchor

ROOT = Path(__file__).resolve().parent
UPPER = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
ALPHABET = UPPER + UPPER.lower()
EXTRA_UPPER = 'ҐЄІЇЎӘҒҚҢӨҰҮҺ'
CYRILLIC = ALPHABET + EXTRA_UPPER + EXTRA_UPPER.lower()
PILOT = 'ДдЛлЖжКкФфЦцЩщЪъЫыЮюЯя'
SHARED = dict(zip('АВЕЁМНОРСТХаеёорсух', 'A B E Edieresis M H O P C T X a e edieresis o p c y x'.split()))
SHARED.update({'І':'I','і':'i','Ї':'Idieresis','ї':'idieresis'})
PROFILE = {
    'Д':(.985, .58), 'д':(.995,.60), 'Л':(1,.68), 'л':(1,.68),
    'Ж':(1.027,.44), 'ж':(1.032,.43), 'К':(1,.55), 'к':(1.015,.54),
    'Ф':(1.023,.57), 'ф':(1.028,.57), 'Ц':(1,.61), 'ц':(1,.62),
    'Щ':(1.012,.53), 'щ':(1.014,.53), 'Ъ':(1,.64), 'ъ':(1,.64),
    'Ы':(1.008,.64), 'ы':(1.008,.63), 'Ю':(1.012,.55), 'ю':(1.014,.56),
    'Я':(1,.56), 'я':(1,.57),
}


def name(char):
    return 'uni%04X' % ord(char)


class Segments(BasePen):
    """Normalized complex-coordinate cubic segments, including closing edges."""
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.contours = []

    def _moveTo(self, p):
        self.start = self.last = complex(*p)
        self.current = []

    def _lineTo(self, p):
        end = complex(*p)
        diff = end - self.last
        self.current.append((self.last,self.last+diff/3,end-diff/3,end,True))
        self.last = end

    def _curveToOne(self, a,b,c):
        self.current.append((self.last,complex(*a),complex(*b),complex(*c),False))
        self.last = complex(*c)

    def _closePath(self):
        if self.last != self.start:
            self._lineTo((self.start.real,self.start.imag))
        self.contours.append(self.current)


def paths(gs, key):
    pen = Segments(gs)
    gs[key].draw(pen)
    return pen.contours


@lru_cache(None)
def donor(italic):
    return TTFont(ROOT/'references'/('InterVariable-Italic.woff2' if italic else 'InterVariable.woff2'))


def stems(contours, height):
    # Both H drawings have uninterrupted straight sides at a quarter cap height.
    cuts = []
    for contour in contours:
        for a,b,c,d,line in contour:
            if min(a.imag,d.imag) < height < max(a.imag,d.imag):
                cuts.append((a+(d-a)*(height-a.imag)/(d.imag-a.imag)).real)
    cuts.sort()
    return cuts[1]-cuts[0]


def unit(z):
    return z / abs(z) if z else 0j


@lru_cache(None)
def corner_map(italic, key):
    gs = donor(italic).getGlyphSet()
    result = []
    for contour in paths(gs,key):
        joints = []
        for i, (a,b,c,d,line) in enumerate(contour):
            prev = contour[i-1]
            incoming = unit(a-prev[2]) or unit(a-prev[0])
            outgoing = unit(b-a) or unit(d-a)
            dot = (incoming.conjugate()*outgoing)
            angle = degrees(acos(max(-1,min(1,dot.real))))
            # TT outlines wind clockwise on the outside. Keep shallow extrema
            # intact. Tight inside joins get a smaller, independently tuned fillet.
            joints.append((angle, dot.imag < 0) if angle > 23 and abs(dot.imag)>.025 else None)
        result.append(joints)
    return result


def split(segment,t):
    a,b,c,d = segment
    ab,bc,cd = a+(b-a)*t,b+(c-b)*t,c+(d-c)*t
    left,right = ab+(bc-ab)*t,bc+(cd-bc)*t
    mid = left+(right-left)*t
    return (a,ab,left,mid),(mid,right,cd,d)


def pos(z):
    return (round(z.real,3),round(z.imag,3))


def rounded(pen, contour, joints, radius, inside):
    assert len(contour)==len(joints), 'incompatible donor contour'
    before, after = [0.0]*len(contour), [0.0]*len(contour)
    for i,joint in enumerate(joints):
        if joint is None:
            continue
        angle,outer = joint
        r = radius if outer else inside
        amount = max(.17,r)*min(1.5,tan(radians(angle/2)))
        prev, curr = contour[i-1],contour[i]
        before[i-1] = min(.475, amount/max(.1,3*abs(prev[3]-prev[2])))
        after[i] = min(.475, amount/max(.1,3*abs(curr[1]-curr[0])))
    parts = []
    for i,s in enumerate(contour):
        keep = split(s[:4],1-before[i])[0]
        parts.append(split(keep,after[i]/(1-before[i]))[1])
    pen.moveTo(pos(parts[0][0]))
    for i,(a,b,c,d) in enumerate(parts):
        if contour[i][4]:
            pen.lineTo(pos(d))
        else:
            pen.curveTo(pos(b),pos(c),pos(d))
        j=(i+1)%len(parts)
        if joints[j]:
            e,tip=parts[j][0],contour[j][0]
            # Cubic circular-quarter approximation at 90 degrees.
            pen.curveTo(pos(d+.5523*(tip-d)),pos(e+.5523*(tip-e)),pos(e))
    pen.closePath()


class Drawing:
    def __init__(self,ufo,opsz,weight,rond):
        self.ufo=ufo
        self.italic=bool(ufo.info.italicAngle)
        self.font=donor(self.italic)
        self.rond=rond
        self.opsz=opsz
        self.stem=stems(paths(ufo,'H'),ufo.info.capHeight*.25)
        # Fit actual black width, including the independently edited statics.
        low,high=100,900
        for _ in range(10):
            mid=(low+high)/2
            gs=self.font.getGlyphSet(location={'wght':mid,'opsz':max(14,opsz)})
            if stems(paths(gs,'H'),self.font['OS/2'].sCapHeight*.25)<self.stem:
                low=mid
            else:
                high=mid
        self.gs=self.font.getGlyphSet(location={'wght':(low+high)/2,'opsz':max(14,opsz)})
        self.shift=17 if opsz==9 else 0
        self.cmap=self.font.getBestCmap()
        self.scale_y={}
        for upper,flat,target in [(True,'H',ufo.info.capHeight),(False,self.cmap[ord('и')],ufo.info.xHeight)]:
            bounds=BoundsPen(self.gs)
            self.gs[flat].draw(bounds)
            self.scale_y[upper]=target/bounds.bounds[3]

    def glyph(self,ch):
        g=Glyph(name(ch),unicodes=[ord(ch)])
        if ch in SHARED:
            base=self.ufo[SHARED[ch]]
            g.width=base.width
            g.components.append(Component(base.name))
            g.anchors=[Anchor(a.x,a.y,name=a.name) for a in base.anchors]
            return g
        ref='H' if ch.isupper() else 'n'
        key=self.cmap[ord(ch)]
        target=self.ufo[ref].width-2*self.shift
        ratio=target/self.gs[ref].width
        width_factor,round_factor=PROFILE.get(ch,(1,.61))
        sx=(1+(ratio-1)*.75)*width_factor
        sy=self.scale_y[ch.isupper()]
        donor_width=self.gs[key].width
        # The shorter optical design opens both bearings equally.
        g.width=round(donor_width*sx+2*self.shift)
        shear=(tan(radians(-self.ufo.info.italicAngle))-tan(radians(-self.font['post'].italicAngle))) if self.italic else 0
        zone=self.ufo.info.capHeight if ch.isupper() else self.ufo.info.xHeight
        def fit(p):
            return complex(p.real*sx+self.shift+(p.imag*sy-zone*.5)*shear,p.imag*sy)
        src=paths(self.gs,key)
        masks=corner_map(self.italic,key)
        assert len(src)==len(masks), key
        pen=ReverseContourPen(g.getPen())
        for segs,mask in zip(src,masks):
            fitted=[tuple(fit(p) for p in s[:4])+(s[4],) for s in segs]
            # At Friendly the model H rounds ~34% of a stem. At Round the
            # short terminal edges approach a semicircle. Preserve heavy joins.
            r=self.stem*round_factor*(self.rond/100)**.86
            rounded(pen,fitted,mask,r,r*.17)
        bearing_axis=tan(radians(-self.ufo.info.italicAngle))
        center=g.width*({'Я':.54,'я':.54,'Ы':.51,'ы':.51,'Ю':.55,'ю':.55}.get(ch,.50))
        g.anchors=[Anchor(round(center+zone*.48*bearing_axis),zone,name='top'),
                   Anchor(round(center-zone*.48*bearing_axis),0,name='bottom')]
        return g
