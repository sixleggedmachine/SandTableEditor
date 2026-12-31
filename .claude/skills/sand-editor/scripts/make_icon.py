"""Draws the editor's icon: one unbroken line that opens from the centre as a turning flower.

    python .claude/skills/sand-editor/scripts/make_icon.py NEW.svg

It is docs/images/icon.svg, shown in the README. editor/web/icon.png is a picture of 256 x 256 for
Unraid, and make_tab_icon.py draws the simpler one for browser tabs. PETALS, TURNS and TWIST change
the flower.
"""
import math, random, sys
C, OUT, TURNS, PETALS, TWIST = 256, 151, 6, 8, 1.5
def at(u):                                   # u: 0 in the centre, 1 at the end, on the tip of a petal
    w = TURNS * 2 * math.pi * u + math.radians(-45)
    r = (11 + (OUT - 11) * u) * (1 + 0.185 * u ** 0.8 * math.cos(PETALS * w - TWIST * (u - 1)))
    return C + r * math.cos(w), C + r * math.sin(w)
N = 430
P = [at(i / N) for i in range(N + 1)]
def smooth(p):                               # Catmull-Rom as cubic curves
    d = "M%.1f %.1f" % p[0]
    for i in range(len(p) - 1):
        a, b, c, e = p[max(0, i - 1)], p[i], p[i + 1], p[min(len(p) - 1, i + 2)]
        d += "C%.1f %.1f %.1f %.1f %.1f %.1f" % (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6, *c)
    return d
line, (bx, by) = smooth(P), P[-1]
random.seed(4); grain = ""
for k in range(15):
    y = 20 + k * 34 + random.uniform(-9, 9); grain += "M0 %.0f" % y
    for x in range(0, 512, 128): grain += "q32 %.0f 64 %.0f t64 %.0f" % (random.uniform(-9, 9), random.uniform(-4, 4), random.uniform(-4, 4))
random.seed(9); dots = ["", ""]
for k in range(420):
    dots[k % 2] += "M%.0f %.0fh.01" % (random.uniform(68, 444), random.uniform(68, 444))
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="A sand table seen from above: a steel ball at the end of one line that forms a flower">
<defs>
<linearGradient id="wood" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9a6a45"/><stop offset=".45" stop-color="#6b442b"/><stop offset="1" stop-color="#3d2518"/></linearGradient>
<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e0b084"/><stop offset=".5" stop-color="#8a5b3a" stop-opacity=".25"/><stop offset="1" stop-color="#1d100a"/></linearGradient>
<radialGradient id="sand" cx=".42" cy=".38" r=".75"><stop offset="0" stop-color="#f7e8c6"/><stop offset=".6" stop-color="#e6cf9f"/><stop offset="1" stop-color="#c7a86f"/></radialGradient>
<linearGradient id="led" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4ff0e0"/><stop offset=".5" stop-color="#1fb6c9"/><stop offset="1" stop-color="#7a8cff"/></linearGradient>
<radialGradient id="ball" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#fff"/><stop offset=".18" stop-color="#eef3f6"/><stop offset=".45" stop-color="#a9b6c0"/><stop offset=".75" stop-color="#56636e"/><stop offset="1" stop-color="#1d262d"/></radialGradient>
<radialGradient id="shade"><stop offset=".45" stop-color="#3a2510" stop-opacity=".6"/><stop offset="1" stop-color="#3a2510" stop-opacity="0"/></radialGradient>
<clipPath id="frame"><rect x="12" y="12" width="488" height="488" rx="104"/></clipPath>
<clipPath id="bed"><rect x="58" y="58" width="396" height="396" rx="62"/></clipPath>
<path id="line" d="{line}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
</defs>
<g clip-path="url(#frame)"><rect width="512" height="512" fill="url(#wood)"/><path d="{grain}" fill="none" stroke="#2a170d" stroke-opacity=".28" stroke-width="3"/></g>
<rect x="15" y="15" width="482" height="482" rx="101" fill="none" stroke="url(#edge)" stroke-width="6"/>
<rect x="52" y="52" width="408" height="408" rx="68" fill="#1c0f08"/>
<g clip-path="url(#bed)"><rect x="58" y="58" width="396" height="396" fill="url(#sand)"/>
<path d="{dots[0]}" stroke="#a88652" stroke-opacity=".55" stroke-width="2.4" stroke-linecap="round"/><path d="{dots[1]}" stroke="#fffaf0" stroke-opacity=".7" stroke-width="2.4" stroke-linecap="round"/>
<g fill="none" stroke="url(#led)"><rect x="58" y="58" width="396" height="396" rx="62" stroke-width="44" stroke-opacity=".12"/><rect x="58" y="58" width="396" height="396" rx="62" stroke-width="28" stroke-opacity=".2"/><rect x="58" y="58" width="396" height="396" rx="62" stroke-width="15" stroke-opacity=".4"/></g>
<use href="#line" x="-2.8" y="-2.8" stroke="#fffaf0" stroke-width="15"/><use href="#line" x="3" y="3" stroke="#a8844e" stroke-width="14"/><use href="#line" stroke="#7f5d31" stroke-width="11.500"/><use href="#line" x="1.800" y="1.800" stroke="#c9a96f" stroke-width="7"/></g>
<rect x="56" y="56" width="400" height="400" rx="64" fill="none" stroke="url(#led)" stroke-width="5"/>
<ellipse cx="{bx + 9:.1f}" cy="{by + 11:.1f}" rx="42" ry="40" fill="url(#shade)"/>
<circle cx="{bx:.1f}" cy="{by:.1f}" r="31" fill="url(#ball)"/><path d="M{bx - 20:.1f} {by + 17:.1f}a27 27 0 0 0 43 -7" fill="none" stroke="#5ff2e6" stroke-opacity=".75" stroke-width="3.500" stroke-linecap="round"/><ellipse cx="{bx - 10:.1f}" cy="{by - 13:.1f}" rx="9" ry="6" transform="rotate(-38 {bx - 10:.1f} {by - 13:.1f})" fill="#fff"/>
</svg>
'''
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write(svg); print(len(svg), "bytes, ball at", round(bx), round(by))
