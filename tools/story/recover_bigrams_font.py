"""Recover the bigram list of the INSTALLED font by brute-force shape matching (no corpus needed)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
from gfxfont import iter_tags, parse_font3
import build, arenc, buildfont as bf

with open(DATA, 'rb') as f:
    f.seek(build.FONT_ARCH); fa = f.read(build.FONT_ARCH_LEN)
gfx = b''.join(c for o, u, c in carve(fa, 1) if o >= build.KFONT_START)
for code, st, pos, ln in iter_tags(gfx):
    if code == 75:
        ft = parse_font3(gfx[pos:pos + ln])
        if ft['name'] == b'suite_medium\x00':
            good = dict(zip(ft['codes'], ft['shapes'])); break
reg = bf.ArabicGlyphs('C:/Windows/Fonts/segoeui.ttf', scale=1.1)
arenc.load_bigrams([])
# sanity: single glyphs must match exactly
bad = [c for s, c in arenc.SINGLE.items() if bytes(reg.build([s])[0]) != bytes(good.get(c, b''))]
print('single glyph mismatches', len(bad))
want = {bytes(good[c]): c for c in arenc.BIGRAM_CODES if c in good}
singles = list(arenc.SINGLE.values())
found = {}
for l in singles:
    for r in singles:
        sh, adv = reg.build([arenc.INV.get(l, l), arenc.INV.get(r, r)])
        c = want.get(bytes(sh))
        if c is not None and c not in found: found[c] = [l, r]
out = [found.get(c) for c in arenc.BIGRAM_CODES]
print('bigram codes', len(arenc.BIGRAM_CODES), 'in font', len(want), 'matched', sum(p is not None for p in out))
# keep order; codes absent from the font stay unused
pairs = [p for p in out]
n = 0
for p in pairs:
    if p is None: break
    n += 1
json.dump(pairs[:n], open(os.path.join(WS, 'bigrams_installed.json'), 'w'))
print('saved', n)
