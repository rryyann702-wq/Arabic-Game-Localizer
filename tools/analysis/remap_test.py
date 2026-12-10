"""Simulate: give the most frequent glyph codes a shared UTF-8 lead byte -> better zlib compression?"""
import sys, os, json, pickle, zlib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arenc

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
K = per['korean']
logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
arenc.load_bigrams(json.load(open(os.path.join(W, 'tm', 'bigrams.json'))))
codes = set(arenc.SINGLE.values()) | set(arenc.BIGRAMS.values())
freq = Counter()
for a in list(logical.values())[::5]:
    for ch in arenc.encode_game(a):
        if ord(ch) in codes: freq[ord(ch)] += 1
# target order: whole lead-byte pages first (DA page 0680-06BF, DD 0750-077F, ...)
pages = [range(0x0680, 0x06C0), range(0x0750, 0x0780), range(0x0712, 0x0730), range(0x0780, 0x07A6),
         range(0x0620, 0x0640), range(0x0641, 0x064B), range(0x0671, 0x0680), range(0x06C0, 0x06D4)]
pool = set(arenc.POOL) - set(arenc.KEEP)
target = [c for pg in pages for c in pg if c in pool]
target += [c for c in arenc.POOL if c in pool and c not in target]
ranked = [c for c, _ in freq.most_common()] + [c for c in codes if c not in freq]
remap = {old: new for old, new in zip(ranked, target)}
print('codes', len(codes), 'targets', len(target))
for ri in map(int, sys.argv[1:]):
    ks = b'\0'.join(K[ri].values())
    p0, p1 = [], []
    for h, v in K[ri].items():
        a = logical.get(f'{ri}:{h:08x}')
        if not a: p0.append(v); p1.append(v); continue
        g = arenc.encode_game(a)
        p0.append(g.encode('utf8'))
        p1.append(''.join(chr(remap.get(ord(c), ord(c))) for c in g).encode('utf8'))
    s0, s1 = b'\0'.join(p0), b'\0'.join(p1)
    print(ri, 'korean', len(zlib.compress(ks, 9)), 'now', len(zlib.compress(s0, 9)), 'remapped', len(zlib.compress(s1, 9)))
