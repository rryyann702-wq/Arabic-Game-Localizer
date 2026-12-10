"""Compare two builds: character classes in strings, per-table differences, suspicious chars."""
import sys, os, pickle, re
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import LANGS, carve
from strtab import parse, strings
import build

def load(path):
    with open(path, 'rb') as f:
        f.seek(LANGS['korean']); kr = f.read(0xB09000)
    res = []
    for o, u, c in carve(kr, 1):
        if c[0x10:0x14] == b'0DRP' or not res: res.append(bytearray(c))
        else: res[-1] += c
    out = {}
    for ri, c in enumerate(res):
        c = bytes(c); ds = parse(c)
        if ds is None: continue
        recs, _, _ = strings(c, ds)
        for h, i in build.key_index(c, ds).items():
            out[(ri, h)] = recs[i][4]
    return out

def cls(ch):
    o = ord(ch)
    if o < 0x20: return f'ctrl{o:02x}'
    if o < 0x80: return 'ascii'
    if 0x0600 <= o <= 0x07FF: return 'arabic_code'
    return f'other{o:04x}'

if __name__ == '__main__':
    A = load(sys.argv[1]); B = load(sys.argv[2])
    ca, cb = Counter(), Counter()
    for k, v in A.items(): ca.update(cls(c) for c in v.decode('utf8', 'replace'))
    for k, v in B.items(): cb.update(cls(c) for c in v.decode('utf8', 'replace'))
    for k in sorted(set(ca) | set(cb), key=lambda k: -(ca[k] + cb[k]))[:25]:
        if ca[k] != cb[k]: print(f'{k:14} {ca[k]:>9} {cb[k]:>9}')
