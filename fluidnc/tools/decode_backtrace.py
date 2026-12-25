import json, bisect, sys
d = json.load(open(sys.argv[1]))
syms = d["symbols"]; keys = [s[0] for s in syms]
for a in sys.argv[2:]:
    v = int(a, 16)
    if v >> 30 == 2: v = (v & 0x3fffffff) | 0x40000000
    i = bisect.bisect_right(keys, v) - 1
    s = syms[i]
    print("0x%08x  %s +%d   %s:%s" % (v, s[1], v - s[0], s[2], s[3] if len(s) > 3 else ""))
