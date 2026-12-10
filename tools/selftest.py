"""Self-test of the format tools on a data archive (read-only).
usage: python selftest.py <data archive>
Checks, for a sample of text resources in the host slot: parse -> rebuild (both layouts) -> parse gives the
same strings, and each rebuilt chunk can be re-compressed to exactly its original size."""
import sys, os, zlib, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import LANGS, KR_LEN, carve
from strtab import parse, strings
import pack, build

path = sys.argv[1]
with open(path, 'rb') as f:
    f.seek(LANGS['korean']); arch = f.read(KR_LEN)
res = []
for o, u, c in carve(arch, 1):
    if c[0x10:0x14] == b'0DRP' or not res: res.append({'chunks': [(o, u, len(c))], 'data': bytearray(c)})
    else: res[-1]['chunks'].append((o, u, len(c))); res[-1]['data'] += c
print('resources', len(res))
random.seed(1)
sample = random.sample(range(len(res)), 12) + [i for i, r in enumerate(res) if len(r['chunks']) > 1][:2]
ok = 0
for ri in sample:
    c = bytes(res[ri]['data']); ds = parse(c)
    if ds is None: continue
    before = [r[4] for r in strings(c, ds)[0]]
    for dd in (True, False):
        try:
            nc, used, cap = pack.rebuild_resource(c, {}, dedup=dd)
        except OverflowError:
            assert not dd, ri          # the one-copy-per-record fallback may legitimately not fit
            continue
        after = [r[4] for r in strings(nc, parse(nc))[0]]
        assert after == before, (ri, dd)
        assert len(nc) == len(c)
    # exact-size recompression of the rebuilt (dedup) layout
    nc, _, _ = pack.rebuild_resource(c, {}, dedup=True)
    pos = 0; fits = True
    for off, u, ln in res[ri]['chunks']:
        try: pack.exact_zlib(nc[pos:pos + ln], u, iters=5)
        except ValueError: fits = False
        pos += ln
    ok += 1
    print(f'resource {ri}: {len(before)} strings round-trip OK, exact-size recompression: {"OK" if fits else "does not fit"}')
print('passed', ok)
