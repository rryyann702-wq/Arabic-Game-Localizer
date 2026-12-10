"""Build the patched archive: host-language text slot -> Arabic, host fontlib + Arabic glyphs.

Hard constraints of the target format:
- every zlib chunk must keep its ORIGINAL compressed length (the archive TOC is encrypted and the
  streaming reader requests exactly that many bytes) -> pack.exact_zlib pads with empty deflate blocks
- each text resource keeps its original blob capacity
- a string is never written empty (empty subtitles can stall scripted conversations)
"""
import sys, os, json, struct, shutil, hashlib, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resources import resources
from strtab import parse, strings, T_HM
import pack, arenc, buildfont as bf
from common import BACKUP, LANGS, carve, W

FONT_ARCH = 0x0A3FE000; FONT_ARCH_LEN = 21618688; KFONT_START = 0x1363000
ORIG_ARCH = None

def key_index(c, ds):
    """32-bit key hash -> record index, read from the resource's hashmap (groups of 16 ctrl + 16 slots)"""
    hm = [d for d in ds if d[0] == T_HM][0]
    m = {}
    for g in range(hm[1] // 272):
        b = hm[2] + g * 272; ctrl = c[b:b + 16]
        for j in range(16):
            if ctrl[j] < 0x80:
                h = struct.unpack_from('<I', c, b + 16 + 16 * j)[0]
                m[h] = struct.unpack_from('<Q', c, b + 24 + 16 * j)[0] >> 24
    return m

def slot16(u):
    return u          # exact size: rounding up crashed the streaming reader

def pack_chunks(data, chunks):
    """compress each chunk to exactly its original length; unchanged chunks reuse original bytes"""
    out = []; pos = 0
    for off, used, ln in chunks:
        part = data[pos:pos + ln]; pos += ln
        orig = bytes(ORIG_ARCH[off:off + used])
        try:
            if zlib.decompress(orig) == part: out.append(orig); continue
        except zlib.error:
            pass
        out.append(pack.exact_zlib(part, used))
    return out

def build_text(translations, log=print):
    """translations[(ri, h)] or translations[h] = (best_bytes, english_bytes|None, shorter_arabic|None)"""
    global ORIG_ARCH
    d, res = resources('korean')
    arch = bytearray(d); ORIG_ARCH = d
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
        steps += [(i, 'fb') for i in sorted(cand, key=lambda i: len(cand[i][0]), reverse=True)]
        steps += [(i, 'sp') for i in sorted(cand, key=lambda i: len(fb(i)), reverse=True) if fb(i) != b' ']

        def attempt(k, exact):
            mode = {i: 'ar' for i in cand}
            for i, lv in steps[:k]: mode[i] = lv
            new = {i: (cand[i][0] if m == 'ar' else cand[i][2] if m == 'ars' else fb(i) if m == 'fb' else b' ')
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
            stats[m] = stats.get(m, 0) + 1
            stats.setdefault('mode', {})[idx2h[i]] = m
    return bytes(arch), stats

def build_font(scale=1.1):
    """inject Arabic glyphs (Segoe UI outlines) into the two host fonts, same tag sizes"""
    with open(BACKUP, 'rb') as f:
        f.seek(FONT_ARCH); fa = bytearray(f.read(FONT_ARCH_LEN))
    st = [(o, u, c) for o, u, c in carve(bytes(fa), 1) if o >= KFONT_START]
    gfx = b''.join(c for o, u, c in st)
    reg = bf.ArabicGlyphs('C:/Windows/Fonts/segoeui.ttf', scale=scale)
    bold = bf.ArabicGlyphs('C:/Windows/Fonts/segoeuib.ttf', scale=scale)
    new, log = bf.rebuild_gfx(gfx, reg, bold, target_len=len(gfx))
    pack.write_chunks(fa, [(o, u, len(c)) for o, u, c in st], new)
    return bytes(fa)

def assemble(text_arch, font_arch, out_path):
    shutil.copyfile(BACKUP, out_path)
    os.chmod(out_path, 0o666)
    with open(out_path, 'r+b') as f:
        f.seek(LANGS['korean']); f.write(text_arch)
        f.seek(FONT_ARCH); f.write(font_arch)
    return hashlib.sha256(open(out_path, 'rb').read()).hexdigest()
