"""Find installed strings that show only punctuation (no letters) while the English has words; and glyphs missing from font."""
import sys, os, json, pickle, re
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import LANGS, carve
from strtab import parse, strings
import build, arenc

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
b = open(os.path.join(W, 'build', 'data.rpf.final'), 'rb').read()
kr = b[LANGS['korean']:LANGS['korean'] + 0xB09000]
res = []
for o, u, c in carve(kr, 1):
    if c[0x10:0x14] == b'0DRP' or not res: res.append(bytearray(c))
    else: res[-1] += c
per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
E = per['american']
logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
arenc.load_bigrams(json.load(open(os.path.join(W, 'tm', 'bigrams.json'))))
glyphs = set(arenc.SINGLE.values()) | set(arenc.BIGRAMS.values()) | set(arenc.KEEP)
TOK = re.compile(r'~[^~]*~')
punct_only = []; missing = Counter(); nmiss = 0
for ri, c in enumerate(res):
    c = bytes(c); ds = parse(c)
    if ds is None: continue
    recs, _, _ = strings(c, ds)
    for h, i in build.key_index(c, ds).items():
        s = recs[i][4].decode('utf8', 'replace'); e = E[ri].get(h, b'').decode('utf8', 'replace')
        vis = TOK.sub('', s)
        if re.search('[A-Za-z]{2,}', TOK.sub('', e)) and vis.strip() and not re.search(r'[A-Za-z0-9\u0600-\u07FF]', vis):
            punct_only.append((ri, e[:70], s[:30], logical.get(f'{ri}:{h:08x}', '')[:50]))
        bad = [ch for ch in vis if ord(ch) > 0x7F and ord(ch) not in glyphs]
        if bad: nmiss += 1; missing.update(bad)
print('punct-only strings', len(punct_only))
for x in punct_only[:15]: print(x)
print('strings with chars not in font', nmiss, [(hex(ord(k)), v) for k, v in missing.most_common(15)])
