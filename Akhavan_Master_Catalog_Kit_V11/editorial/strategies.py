"""Parameterized center/scale grammars on a normalized page design canvas."""
import math
from dataclasses import dataclass

import numpy as np


def horizontal(n, y=.49):
    return [(x,y) for x in np.linspace(.22,.78,n)]


def vertical(n, x=.50):
    return [(x,y) for y in np.linspace(.18,.79,n)]


def bands(n, columns=3, stagger=0):
    cells=[]
    counts=[min(columns,n-i) for i in range(0,n,columns)]
    for j,k in enumerate(counts):
        center=.5+stagger*(-1)**j
        gap=min(.30,.65/max(1,k-1))
        cells.extend((center+(i-(k-1)/2)*gap,.22+j*.62/max(1,len(counts)-1)) for i in range(k))
    return cells


def orbit(n, radius_x=.31, radius_y=.31, turn=-math.pi/2):
    return [(.5+radius_x*math.cos(turn+math.tau*i/n),.48+radius_y*math.sin(turn+math.tau*i/n)) for i in range(n)]


def hero_side(n):
    return [(.28,.39),*vertical(n-1,.76)]


def group_hero(n):
    return [*[(x,.26) for x,_ in horizontal(2)],*[(x,.76) for x,_ in horizontal(n-2)]]


def diagonal(n, slope=.70):
    return [(x,.50+(x-.5)*slope) for x,_ in horizontal(n)]


def spline(n):
    return [(.5+.29*math.sin((y-.5)*math.tau/.88),y) for _,y in vertical(n)]


def zig(n):
    return [(.29 if i%2==0 else .70,y) for i,(_,y) in enumerate(vertical(n))]


def triangle(n):
    lower=max(2,n//2)
    return [(.5,.18),*[(x,.69) for x,_ in horizontal(lower)],
            *[(x,.44) for x,_ in horizontal(n-lower-1)]]


def pyramid(n):
    cells=[]
    remaining=n
    level=1
    while remaining:
        count=min(level,remaining)
        xs=[.5] if count==1 else np.linspace(.20,.80,count)
        cells.extend((float(x),.16+(level-1)*.31) for x in xs)
        level+=1
        remaining-=count
    return cells


def cascade(n):
    return [(.20+.56*(i/(n-1))**.82,.20+.61*(i/(n-1))**1.65) for i in range(n)]


def platforms(n):
    return [(x,.72-.40*((i*2)%3)/2) for i,(x,_) in enumerate(horizontal(n))]


def depth(n):
    first=max(1,n//2)
    return [(x,.24) for x,_ in horizontal(first)] + [(x+.06,.74) for x,_ in horizontal(n-first)]


def overlap(n):
    return [(x,.43+(i%2)*.14) for i,(x,_) in enumerate(horizontal(n))]


def floating(n):
    return [(.5+.3*math.sin(i*2.39),y) for i,(_,y) in enumerate(vertical(n))]


def pedestal(n):
    return [(.53,.37),*[(x,.77) for x,_ in horizontal(n-1)]]


def steps(n):
    return [(x,.68-.30*i/max(1,n-1)) for i,(x,_) in enumerate(horizontal(n))]


def split(n):
    return [*vertical((n+1)//2,.25),*[(.75,y+.09) for _,y in vertical(n//2)]]


def borderless(n):
    return orbit(n,.29,.26,math.pi/4)


def ingredient(n):
    return [(.24,.24),*[(x,.51+(.9-x)*.3) for x,_ in horizontal(n-1)]]


def luxury(n):
    return [(.32,.33),(.71,.63),(.63,.24)][:n]


def corner(n):
    return [(.24,.21),*[(.74-.32*i/max(1,n-1),y) for i,(_,y) in enumerate(vertical(n-1))]]


def offset(n):
    return [(.61,.30),*[(x,.74) for x,_ in horizontal(n-1)]]


def panoramic(n):
    return [(x,.60-.10*(1-((x-.5)/.3)**2)) for x,_ in horizontal(n)]


def sizes(n):
    return [(x,.59) for x,_ in horizontal(n)]


def flavors(n):
    return [(x,.40+.20*(1-math.cos(i*math.pi/max(1,n-1)))/2) for i,(x,_) in enumerate(horizontal(n))]


def cluster(n):
    return [(.50,.45),*orbit(n-1,.30,.34,math.pi/6)]


def spreads(n):
    return [(x,.31+.36*(x-.20)) for x,_ in horizontal(n)]


def dual(n):
    extras=n-2
    return [(.25,.33),(.75,.38),*[(x,.79) for x,_ in horizontal(extras)]]


def mosaic(n):
    return [(.24,.24),(.64,.22),(.29,.64),(.73,.56),(.71,.82),(.20,.85)][:n]


def hybrid(n):
    return [(.27,.29),*[(x,y+.05) for x,y in bands(n-1,2,.05)]] if n>4 else hero_side(n)


def dense(n):
    return bands(n,3,0)


def free(n):
    centers=[(.28,.26)]
    # Maximin placement with a directional weighting and reserved upper corner.
    grid=[(x,y) for x in np.linspace(.19,.81,8) for y in np.linspace(.18,.79,9)
          if x<.72 or y>.29]
    while len(centers)<n:
        centers.append(max(grid,key=lambda c:min((c[0]-x)**2+(c[1]-y)**2 for x,y in centers)+.02*c[0]))
    return centers


@dataclass(frozen=True)
class Strategy:
    name: str
    centers: object
    minimum: int
    maximum: int
    emphasis: float
    field: str
    affinity: str


STRATEGIES = (
    Strategy("asymmetric-editorial", lambda n: bands(n,2,.05),2,8,1.30,"sweep","contrast"),
    Strategy("large-hero-with-variants", hero_side,2,4,1.65,"side","hero"),
    Strategy("multi-product-group-hero", group_hero,3,6,1.30,"upper","cluster"),
    Strategy("diagonal-flow", diagonal,2,5,1.16,"crease","step"),
    Strategy("s-curve", spline,3,6,1.16,"sweep","contrast"),
    Strategy("z-shaped-flow", zig,3,7,1.25,"double","step"),
    Strategy("radial", orbit,3,7,1.03,"oval","cluster"),
    Strategy("triangular", triangle,3,7,1.30,"upper","triangular"),
    Strategy("pyramid", pyramid,3,6,1.25,"upper","triangular"),
    Strategy("cascading", cascade,2,6,1.10,"crease","step"),
    Strategy("staggered-platforms", platforms,3,5,1.10,"steps","platform"),
    Strategy("layered-foreground-background", depth,3,7,1.25,"lower","cluster"),
    Strategy("controlled-overlap", overlap,2,5,1.12,"lower","cluster"),
    Strategy("floating-products", floating,2,5,1.14,"oval","contrast"),
    Strategy("architectural-pedestal", pedestal,2,5,1.52,"steps","platform"),
    Strategy("stepped-family", steps,2,6,1.00,"steps","step"),
    Strategy("split-editorial", split,2,8,1.20,"split","split"),
    Strategy("borderless-scene", borderless,3,7,1.17,"fade","panorama"),
    Strategy("ingredient-led", ingredient,2,5,1.38,"lower","cluster"),
    Strategy("negative-space-luxury", luxury,2,3,1.29,"side","luxury"),
    Strategy("corner-anchored", corner,2,5,1.42,"sweep","contrast"),
    Strategy("offset-hero", offset,2,5,1.50,"upper","hero"),
    Strategy("panoramic-family", panoramic,2,5,1.00,"lower","panorama"),
    Strategy("size-progression", sizes,2,5,1.00,"crease","step"),
    Strategy("flavor-progression", flavors,2,5,1.00,"fade","panorama"),
    Strategy("organic-cluster", cluster,3,7,1.22,"oval","cluster"),
    Strategy("continuous-facing-spread", spreads,2,5,1.16,"seam","panorama"),
    Strategy("dual-hero-balance", dual,2,5,1.33,"double","hero"),
    Strategy("editorial-mosaic", mosaic,3,6,1.15,"split","mosaic"),
    Strategy("hybrid-hero-assortment", hybrid,3,5,1.46,"side","hero"),
    Strategy("adaptive-high-density", dense,4,8,1.04,"fade","mosaic"),
    Strategy("freeform-constraint-editorial", free,2,8,1.32,"sweep","luxury"),
)
