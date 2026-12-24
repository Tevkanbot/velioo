"""Estimate optical edge clearances at common heights, including descenders."""
from math import floor
from drawing import paths

BOTTOM = -600
TOP = 2440
STEP = 16


def edge_profile(glyphs, name):
    crossings = [[] for _ in range((TOP - BOTTOM) // STEP)]
    for contour in paths(glyphs, name):
        for a, b, c, d, line in contour:
            previous = a
            count = 1 if line else 12
            for i in range(1, count + 1):
                t = i / count
                end = a*(1-t)**3 + 3*b*(1-t)**2*t + 3*c*(1-t)*t*t + d*t**3
                low, high = sorted((previous.imag, end.imag))
                start = max(0, floor((low-BOTTOM)/STEP))
                finish = min(len(crossings), floor((high-BOTTOM)/STEP)+1)
                for j in range(start, finish):
                    y = BOTTOM + STEP*j + STEP/2
                    if low <= y < high:
                        x = previous.real + (end.real-previous.real)*(y-previous.imag)/(end.imag-previous.imag)
                        crossings[j].append(x)
                previous = end
    return {j:(min(xs),max(xs)) for j,xs in enumerate(crossings) if xs}


def clearance(left, right, advance):
    return min((advance + edges[0] - left[j][1] for j,edges in right.items() if j in left),default=float('inf'))
