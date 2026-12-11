"""build.build_text with one extra ladder step for the story pack: a line whose Arabic does not fit
falls back to its full English line before any shorter label or blank. Generated from tools/build.py."""
import os, zlib
from build import parse, key_index, slot16, pack_chunks, pack
import build
ORIG_ARCH = None

def build_text(translations, log=print):
    """translations[(ri, h)] or translations[h] = (best_bytes, english_bytes|None, shorter_arabic|None)"""
    global ORIG_ARCH
    d, res = build.resources('korean')
    arch = bytearray(d); ORIG_ARCH = d; build.ORIG_ARCH = d; build.ORIG_ARCH = d
    stats = {'changed_res': 0, 'strings': 0, 'overflow': []}
    for ri, r in enumerate(res):
        if os.environ.get('ONLY_RI') and str(ri) not in os.environ['ONLY_RI'].split(','): continue
        c = bytes(r['data']); ds = parse(c)
        if ds is None: continue
        ki = key_index(c, ds)
        idx2h = {i: h for h, i in ki.items()}
        cand = {}
        for h, i in ki.items():
            v = translations.get((ri, h), translations.get(h))
            if v is None: continue
            v = v if isinstance(v, tuple) else (v, None, None)
            if len(v) == 2: v = (v[0], v[1], None)
            cand[i] = v
        if not cand: continue

        def fb(i):
            e = cand[i][1]
            return e if (e is not None and len(e) <= 24) else b' '      # never empty
        # downgrade ladder when a table does not fit:
        #   shorter Arabic (biggest saving first) -> short English label / single space -> space
        steps = [(i, 'ars') for i in sorted((i for i in cand if cand[i][2] is not None),
                                            key=lambda i: len(cand[i][0]) - len(cand[i][2]), reverse=True)]
        # story pack: per line choose English or blank by bytes saved; a blank must save W times more
        W = float(os.environ.get('STORY_BLANK_W', '0.5'))
        pick = []
        for i in cand:
            a, e = cand[i][0], cand[i][1]
            se = len(a) - len(e) if e is not None and e != a else -1
            ss = (len(a) - 1) * W
            if se <= 0 and ss <= 0: continue
            pick.append((max(se, ss), i, 'en' if se >= ss else 'sp'))
        steps += [(i, m) for _, i, m in sorted(pick, key=lambda t: t[0], reverse=True)]
        steps += [(i, 'fb') for i in sorted(cand, key=lambda i: len(cand[i][0]), reverse=True)]
        steps += [(i, 'sp') for i in sorted(cand, key=lambda i: len(fb(i)), reverse=True) if fb(i) != b' ']

        def attempt(k, exact):
            mode = {i: 'ar' for i in cand}
            for i, lv in steps[:k]: mode[i] = lv
            new = {i: (cand[i][0] if m == 'ar' else cand[i][2] if m == 'ars' else cand[i][1] if m == 'en' else fb(i) if m == 'fb' else b' ')
                   for i, m in mode.items()}
            for dd in (True, False):            # dedup layout first, then one copy per record
                try:
                    nc, used, cap = pack.rebuild_resource(c, new, dedup=dd)
                except OverflowError:
                    continue
                ok_ = True; pos = 0
                for off, u, ln in r['chunks']:
                    part = nc[pos:pos + ln]
                    if not exact and pack.quick_size(part) * 0.955 > slot16(u):
                        try: same = zlib.decompress(bytes(ORIG_ARCH[off:off + u])) == part
                        except zlib.error: same = False
                        if not same: ok_ = False; break
                    pos += ln
                if not ok_: continue
                if not exact: return True, mode
                try: return pack_chunks(nc, r['chunks']), mode
                except ValueError: continue
            return None, mode

        k = 0
        blobs, mode = attempt(0, True)
        if blobs is None:
            lo, hi = 0, len(steps)
            while lo < hi:                       # smallest k that passes the quick check
                mid = (lo + hi) // 2
                ok, _ = attempt(mid, False)
                if ok: hi = mid
                else: lo = mid + 1
            k = lo
            while True:                          # then exact compression, stepping forward if needed
                blobs, mode = attempt(k, True)
                if blobs is not None or k >= len(steps): break
                k = min(len(steps), k + max(1, len(steps) // 200))
        if blobs is None:
            stats['overflow'].append((ri, 'unchanged')); continue
        for (off, used_, ln), z in zip(r['chunks'], blobs): arch[off:off + len(z)] = z
        stats['changed_res'] += 1
        for i, m in mode.items():
            if m == 'fb': m = 'english' if fb(i) != b' ' else 'blank_subtitle'
            elif m == 'sp': m = 'blank_subtitle'
            elif m == 'en': m = 'english_fallback'
            stats[m] = stats.get(m, 0) + 1
            stats.setdefault('mode', {})[idx2h[i]] = m
    return bytes(arch), stats

