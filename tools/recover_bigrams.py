"""Recover the exact bigram list of the known-good build by matching its font glyph shapes."""
import sys, os, json
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import carve
from gfxfont import iter_tags, parse_font3
import build, arenc, buildfont as bf

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GOOD = os.path.join(W, 'backup', 'data.rpf.llm_1dca2581')
with open(GOOD, 'rb') as f:
    f.seek(build.FONT_ARCH); fa = f.read(build.FONT_ARCH_LEN)
gfx = b''.join(c for o, u, c in carve(fa, 1) if o >= build.KFONT_START)
for code, st, pos, ln in iter_tags(gfx):
    if code == 75:
        ft = parse_font3(gfx[pos:pos + ln])
        if ft['name'] == b'suite_medium\x00':
            good = dict(zip(ft['codes'], ft['shapes'])); break
reg = bf.ArabicGlyphs('C:/Windows/Fonts/segoeui.ttf', scale=1.1)
# candidate pairs: every pair of single glyph codes seen in the corpus
logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
arenc.load_bigrams([])
codes = set(arenc.SINGLE.values()); pc = Counter()
for a in set(logical.values()):
    s = arenc.encode_game(a)
    for x, y in zip(s, s[1:]):
        if ord(x) in codes and ord(y) in codes: pc[(ord(x), ord(y))] += 1
shape2pair = {}
for (l, r), _ in pc.most_common(3000):
    sh, adv = reg.build([arenc.INV.get(l, l), arenc.INV.get(r, r)])
    shape2pair.setdefault(bytes(sh), (l, r))
out = []
for code in arenc.BIGRAM_CODES:
    p = shape2pair.get(bytes(good.get(code, b'')))
    out.append(p)
print('bigram codes', len(arenc.BIGRAM_CODES), 'matched', sum(p is not None for p in out))
if all(out):
    json.dump([list(p) for p in out], open(os.path.join(W, 'tm', 'bigrams_fixed.json'), 'w'))
    arenc.load_bigrams([list(p) for p in out])
    f2 = build.build_font()
    print('font identical to good build:', f2 == fa)
