"""Export one shaped Velioo line as SVG outlines, preserving the fill rule."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape
from fontTools.pens.svgPathPen import SVGPathPen
from verify import ROOT, TTFont, buffer_font, shape


def svg_line(text, location):
    font=TTFont(ROOT/'fonts/variable/VeliooVariable.ttf')
    glyphs=font.getGlyphSet(location=location)
    hb=buffer_font(font)
    hb.set_variations(location)
    edges=[]
    x=y=0
    for glyph,dx,dy,ox,oy in shape(hb,font,text):
        if glyph=='.notdef':
            raise ValueError('Text includes a character outside Velioo')
        pen=SVGPathPen(glyphs)
        glyphs[glyph].draw(pen)
        if pen.getCommands():
            # Each glyph is a separate filled path. This preserves winding
            # across its overlapping strokes and avoids blending adjacent ink.
            edges.append(f'<path transform="translate({x+ox} {y+oy})" d="{pen.getCommands()}"/>')
        x+=dx
        y+=dy
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x+320} 2980" role="img">'
            f'<title>{escape(text)}</title><g transform="translate(160 2400) scale(1 -1)" fill="#202921" '
            f'fill-rule="nonzero">{"".join(edges)}</g></svg>')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('text')
    parser.add_argument('output',type=Path)
    parser.add_argument('--weight',type=float,default=900)
    parser.add_argument('--opsz',type=float,default=32)
    parser.add_argument('--roundness',type=float,default=100)
    args=parser.parse_args()
    args.output.write_text(svg_line(args.text,{'wght':args.weight,'opsz':args.opsz,'ROND':args.roundness}),encoding='utf-8')
