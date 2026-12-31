"""Draws the icon for small sizes: thinner frame, fewer and bolder turns, bigger ball.

    python .claude/skills/sand-editor/scripts/make_tab_icon.py NEW.svg

It is editor/web/icon.svg (browser tab), and make_icon.py draws the detailed one. After a change,
raise the number behind icon.svg? in editor/web/index.html, or browsers keep showing the old one.
"""
import math, sys
C, OUT, TURNS, PETALS = 256, 142, 2.0, 8
def at(u):
    w = TURNS * 2 * math.pi * u + math.radians(-45)
    r = (20 + (OUT - 20) * u) * (1 + 0.17 * u ** 0.8 * math.cos(PETALS * w - 0.6 * (u - 1)))
    return C + r * math.cos(w), C + r * math.sin(w)
N = 150; P = [at(i / N) for i in range(N + 1)]
d = "M%.0f %.0f" % P[0]
for i in range(N):
    a, b, c, e = P[max(0, i - 1)], P[i], P[i + 1], P[min(N, i + 2)]
    d += "C%.0f %.0f %.0f %.0f %.0f %.0f" % (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6, c[0] - (e[0] - b[0]) / 6, c[1] - (e[1] - b[1]) / 6, *c)
bx, by = P[-1][0] + 14, P[-1][1] - 14
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<defs>
<linearGradient id="wood" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9a6a45"/><stop offset="1" stop-color="#4a2d1c"/></linearGradient>
<radialGradient id="sand" cx=".42" cy=".38" r=".75"><stop offset="0" stop-color="#fbeed0"/><stop offset="1" stop-color="#dcc08a"/></radialGradient>
<linearGradient id="led" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4ff0e0"/><stop offset=".5" stop-color="#1fb6c9"/><stop offset="1" stop-color="#7a8cff"/></linearGradient>
<radialGradient id="ball" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#fff"/><stop offset=".3" stop-color="#dbe3e9"/><stop offset=".65" stop-color="#7b8995"/><stop offset="1" stop-color="#1d262d"/></radialGradient>
</defs>
<rect x="8" y="8" width="496" height="496" rx="104" fill="url(#wood)"/>
<rect x="58" y="58" width="396" height="396" rx="62" fill="url(#sand)" stroke="url(#led)" stroke-width="26"/>
<path d="{d}" fill="none" stroke="#7a5526" stroke-width="25" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="{bx:.0f}" cy="{by:.0f}" r="60" fill="url(#ball)" stroke="#3a2a1a" stroke-width="7"/>
</svg>
'''
open(sys.argv[1], "w", encoding="utf-8", newline="\n").write(svg); print(len(svg), "bytes")
