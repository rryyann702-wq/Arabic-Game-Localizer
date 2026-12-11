"""Parallel build of the Arabic story archive (same rules as story_build.py + story_buildtext.py,
one process per CPU core, about 10x faster), plus a per-line report of what each line became.

Per line sources: reused main-archive Arabic, LLM Arabic, concise LLM Arabic (llm_story_short.json),
English original. When a table's fixed compressed size is exceeded the ladder is:
  concise Arabic (biggest saving first) -> English or blank per line (blank only when it saves
  STORY_BLANK_W x more than English would) -> short English label -> blank.
Usage: python story_mp.py [out.bin]   (env STORY_BLANK_W, default 0.5)
Writes out.bin, out.bin.report.json and out.bin.modes.pkl ({(ri, h): mode}).
"""
import sys, os, json, pickle, re, time, hashlib, zlib
from collections import Counter
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
import build, pack
from build import parse, key_index, slot16

G = {}

def _init(tr_path):
    import build as b
    kr = open(ORIG_KR, 'rb').read()
    G['arc'] = kr; G['res'] = resources_of(kr); b.ORIG_ARCH = kr
    G['tr'] = pickle.load(open(tr_path, 'rb'))
    G['W'] = float(os.environ.get('STORY_BLANK_W', '0.5'))

def build_one(ri):
    r = G['res'][ri]; tr = G['tr']; W = G['W']; ORIG = G['arc']
    c = bytes(r['data']); ds = parse(c)
    if ds is None: return ri, None, {}
    ki = key_index(c, ds)
    idx2h = {i: h for h, i in ki.items()}
    cand = {}
    for h, i in ki.items():
        v = tr.get((ri, h))
        if v is not None: cand[i] = v
    if not cand: return ri, None, {}

    def fb(i):
        e = cand[i][1]
        return e if (e is not None and len(e) <= 24) else b' '
    steps = [(i, 'ars') for i in sorted((i for i in cand if cand[i][2] is not None and len(cand[i][2]) < len(cand[i][0])),
                                        key=lambda i: len(cand[i][0]) - len(cand[i][2]), reverse=True)]
    pick = []
    for i in cand:
        a = cand[i][2] if (cand[i][2] is not None and len(cand[i][2]) < len(cand[i][0])) else cand[i][0]
        e = cand[i][1]
        se = len(a) - len(e) if e is not None and e != cand[i][0] else -1
        ss = (len(a) - 1) * W
        if se <= 0 and ss <= 0: continue
        pick.append((max(se, ss), i, 'en' if se >= ss else 'sp'))
    steps += [(i, m) for _, i, m in sorted(pick, key=lambda t: t[0], reverse=True)]
    steps += [(i, 'fb') for i in sorted(cand, key=lambda i: len(cand[i][0]), reverse=True)]
    steps += [(i, 'sp') for i in sorted(cand, key=lambda i: len(fb(i)), reverse=True) if fb(i) != b' ']

    def val(i, m):
        if m == 'ar': return cand[i][0]
        if m == 'ars': return cand[i][2]
        if m == 'en': return cand[i][1]
        if m == 'fb': return fb(i)
        return b' '

    def attempt(k, exact):
        mode = {i: 'ar' for i in cand}
        for i, lv in steps[:k]: mode[i] = lv
        new = {i: val(i, m) for i, m in mode.items()}
        for dd in (True, False):
            try:
                nc, used, cap = pack.rebuild_resource(c, new, dedup=dd)
            except OverflowError:
                continue
            ok_ = True; pos = 0
            for off, u, ln in r['chunks']:
                part = nc[pos:pos + ln]
                if not exact and pack.quick_size(part) * 0.955 > slot16(u):
                    try: same = zlib.decompress(bytes(ORIG[off:off + u])) == part
                    except zlib.error: same = False
                    if not same: ok_ = False; break
                pos += ln
            if not ok_: continue
            if not exact: return True, mode
            try: return build.pack_chunks(nc, r['chunks']), mode
            except ValueError: continue
        return None, mode

    blobs, mode = attempt(0, True)
    if blobs is None:
        lo, hi = 0, len(steps)
        while lo < hi:
            mid = (lo + hi) // 2
            ok, _ = attempt(mid, False)
            if ok: hi = mid
            else: lo = mid + 1
        k = lo
        while True:
            blobs, mode = attempt(k, True)
            if blobs is not None or k >= len(steps): break
            k = min(len(steps), k + max(1, len(steps) // 200))
    if blobs is None: return ri, None, {}
    out = [(off, z) for (off, used_, ln), z in zip(r['chunks'], blobs)]
    names = {'fb': None, 'sp': 'blank_subtitle', 'en': 'english_fallback', 'ar': 'ar', 'ars': 'ar_short'}
    md = {}
    for i, m in mode.items():
        n = names[m] if m != 'fb' else ('english' if fb(i) != b' ' else 'blank_subtitle')
        md[idx2h[i]] = n
    return ri, out, md

def main(out_path):
    t0 = time.time()
    import story_build
    kr_arc, KR, tr, stats = story_build.prepare()
    tr_path = out_path + '.tr.pkl'
    pickle.dump(tr, open(tr_path, 'wb'), protocol=4)
    order = sorted(range(len(KR)), key=lambda ri: -len(KR[ri]['data']))
    arch = bytearray(kr_arc); modes = {}; bst = Counter(); overflow = []
    with Pool(max(1, (os.cpu_count() or 4) - 1), initializer=_init, initargs=(tr_path,)) as pool:
        for ri, out, md in pool.imap_unordered(build_one, order, chunksize=1):
            if out is None:
                if md == {} and any(k[0] == ri for k in ()): pass
                continue
            for off, z in out: arch[off:off + len(z)] = z
            bst['changed_res'] += 1
            for h, m in md.items():
                bst[m] += 1; modes[(ri, h)] = m
    assert len(arch) == len(kr_arc)
    ta = bytes(arch)
    open(out_path, 'wb').write(ta)
    pickle.dump(modes, open(out_path + '.modes.pkl', 'wb'), protocol=4)
    os.remove(tr_path)
    rep = {'source_stats': dict(stats), 'build': dict(bst), 'W': float(os.environ.get('STORY_BLANK_W', '0.5')),
           'sha256': hashlib.sha256(ta).hexdigest(), 'seconds': round(time.time() - t0)}
    json.dump(rep, open(out_path + '.report.json', 'w'), indent=1)
    print(json.dumps(rep, indent=1), flush=True)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(WS, 'story_korean_arabic.bin'))
