import os
"""Inject Arabic glyphs (private codes from arenc) into the Korean GFX fontlib."""
import struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gfxfont import iter_tags, parse_font3
from fontTools.ttLib import TTFont
import arenc

class BitW:
    def __init__(s): s.bits = []
    def u(s, v, n):
        for i in range(n - 1, -1, -1): s.bits.append((v >> i) & 1)
    def s_(s, v, n):
        s.u(v & ((1 << n) - 1), n)
    def bytes(s):
        b = s.bits + [0] * ((-len(s.bits)) % 8)
        return bytes(int(''.join(map(str, b[i:i + 8])), 2) for i in range(0, len(b), 8))

def sbits(*vals):
    n = 1
    for v in vals:
        while not (-(1 << (n - 1)) <= v < (1 << (n - 1))): n += 1
    return n

def contours_from_ttf(tt, glyphname, S, dx=0, dy=0):
    gs = tt.getGlyphSet()
    glyf = tt['glyf']
    g = glyf[glyphname]
    coords, ends, flags = g.getCoordinates(glyf)
    out = []
    start = 0
    for e in ends:
        pts = [(coords[i][0], coords[i][1], flags[i] & 1) for i in range(start, e + 1)]
        start = e + 1
        if len(pts) < 2: continue
        # expand implied on-curve points
        ex = []
        for i, p in enumerate(pts):
            q = pts[(i + 1) % len(pts)]
            ex.append(p)
            if not p[2] and not q[2]:
                ex.append(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 1))
        # rotate to start on on-curve
        k = next(i for i, p in enumerate(ex) if p[2])
        ex = ex[k:] + ex[:k]
        tr = [(round(x * S + dx), round(-y * S + dy), on) for x, y, on in ex]
        segs = []  # list of ('L',(x,y)) / ('Q',(cx,cy),(x,y))
        i = 1
        n = len(tr)
        while i <= n:
            p = tr[i % n]
            if p[2]:
                segs.append(('L', p[:2])); i += 1
            else:
                a = tr[(i + 1) % n]
                segs.append(('Q', p[:2], a[:2])); i += 2
        out.append((tr[0][:2], segs))
    return out

def area(c):
    pts = [c[0]] + [s[-1] for s in c[1]]
    return sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))) / 2

def reverse_contour(c):
    start, segs = c
    pts = [start] + [s[-1] for s in segs]
    # pts[i] -> pts[i+1] via segs[i]
    rs = []
    for i in range(len(segs) - 1, -1, -1):
        s = segs[i]; frm = pts[i]
        if s[0] == 'L': rs.append(('L', frm))
        else: rs.append(('Q', s[1], frm))
    return (pts[-1], rs)

def encode_shape(contours):
    w = BitW()
    w.u(2, 4); w.u(0, 4)   # NumFillBits=2, NumLineBits=0 (same as original glyphs)
    cx = cy = 0
    first = True
    for start, segs in contours:
        x, y = start
        n = sbits(x, y)
        w.u(0, 1)
        if first:
            w.u(13, 5); w.u(n, 5); w.s_(x, n); w.s_(y, n); w.u(1, 2)   # fs1=1, ls (0 bits)
            first = False
        else:
            w.u(1, 5); w.u(n, 5); w.s_(x, n); w.s_(y, n)
        cx, cy = x, y
        for s in segs:
            if s[0] == 'L':
                dx, dy = s[1][0] - cx, s[1][1] - cy
                if dx == 0 and dy == 0: continue
                n = max(2, sbits(dx, dy))
                w.u(1, 1); w.u(1, 1); w.u(n - 2, 4)
                if dx != 0 and dy != 0:
                    w.u(1, 1); w.s_(dx, n); w.s_(dy, n)
                elif dx == 0:
                    w.u(0, 1); w.u(1, 1); w.s_(dy, n)
                else:
                    w.u(0, 1); w.u(0, 1); w.s_(dx, n)
                cx, cy = s[1]
            else:
                c1x, c1y = s[1][0] - cx, s[1][1] - cy
                a1x, a1y = s[2][0] - s[1][0], s[2][1] - s[1][1]
                n = max(2, sbits(c1x, c1y, a1x, a1y))
                w.u(1, 1); w.u(0, 1); w.u(n - 2, 4)
                w.s_(c1x, n); w.s_(c1y, n); w.s_(a1x, n); w.s_(a1y, n)
                cx, cy = s[2]
    w.u(0, 1); w.u(0, 5)  # end
    return w.bytes()

class ArabicGlyphs:
    def __init__(s, ttf_path, scale=1.0, baseline=0):
        s.tt = TTFont(ttf_path)
        s.cmap = s.tt.getBestCmap()
        upem = s.tt['head'].unitsPerEm
        s.S = 20480 / upem * scale
        s.baseline = baseline
        s.hmtx = s.tt['hmtx']
        # orientation check: game outer contours have negative area
        oc = contours_from_ttf(s.tt, s.cmap[ord('o')], s.S)
        big = max(oc, key=lambda c: abs(area(c)))
        s.flip = area(big) > 0
    def glyph(s, ch, dx=0):
        gn = s.cmap.get(ch)
        if gn is None: return [], 0
        cs = contours_from_ttf(s.tt, gn, s.S, dx, s.baseline)
        if s.flip: cs = [reverse_contour(c) for c in cs]
        adv = round(s.hmtx[gn][0] * s.S)
        return cs, adv
    def build(s, src_chars):
        """src_chars: visual list of source chars (presentation forms) -> (shape bytes, advance)"""
        allc = []; x = 0
        for ch in src_chars:
            cs, adv = s.glyph(ch, x)
            allc += cs; x += adv
        return encode_shape(allc), x

def glyph_table():
    """private code -> list of source chars (visual order)"""
    t = {}
    for src, code in arenc.SINGLE.items(): t[code] = [src]
    for code in arenc.KEEP: t[code] = [code]
    for (l, r), code in arenc.BIGRAMS.items():
        t[code] = [arenc.INV.get(l, l), arenc.INV.get(r, r)]
    return t

BOLD_HINTS = (b'bold', b'heavy', b'pricedown', b'subtract')

def rebuild_font_tag(body, regular, bold, pad_to=None):
    f = parse_font3(body)
    name = f['name']
    gen = bold if any(h in name for h in BOLD_HINTS) else regular
    keep = [(c, sh, adv) for c, sh, adv in zip(f['codes'], f['shapes'], f['adv'])
            if not (0xAC00 <= c <= 0xD7A3 or 0x3130 <= c <= 0x318F or 0x1100 <= c <= 0x11FF or 0x0590 <= c <= 0x07FF)]
    table = glyph_table()
    for code, srcs in table.items():
        sh, adv = gen.build(srcs)
        keep.append((code, sh, adv))
    keep.sort(key=lambda x: x[0])
    codes = [k[0] for k in keep]
    shapes = [k[1] for k in keep]
    advs = [k[2] for k in keep]
    ng = len(keep)
    total_shapes = sum(len(x) for x in shapes)
    wide = (2 * ng + 2 + total_shapes) > 0xFFFF or (f['flags'] & 0x08)
    flags = (f['flags'] | 0x08) if wide else (f['flags'] & ~0x08)
    out = bytearray(struct.pack('<HBBB', f['id'], flags, f['lang'], len(name)) + name + struct.pack('<H', ng))
    osz = 4 if wide else 2
    table_len = osz * (ng + 1)
    offs = []; cur = table_len
    for sh in shapes: offs.append(cur); cur += len(sh)
    # size of everything after the shapes, to compute padding that keeps the tag at pad_to bytes
    tail_len = 2 * ng
    if f['flags'] & 0x80:
        cs_ = set(codes)
        nk = sum(1 for k in f['kern'] if k[0] in cs_ and k[1] in cs_)
        tail_len += 6 + 2 * ng + ng + 2 + nk * (6 if (f['flags'] & 0x04) else 4)
    tail_len += len(f['tail'])
    pad = 0
    if pad_to is not None:
        pad = pad_to - (len(out) + table_len + (cur - table_len) + tail_len)
        if pad < 0: raise ValueError(f'font {name} grew beyond original: {-pad}')
    out += struct.pack(f'<{ng}{"I" if wide else "H"}', *offs) + struct.pack('<I' if wide else '<H', cur + pad)
    for sh in shapes: out += sh
    out += b'\x00' * pad
    out += struct.pack(f'<{ng}H', *codes)
    if f['flags'] & 0x80:
        out += struct.pack('<hhh', f['ascent'], f['descent'], f['leading'])
        out += struct.pack(f'<{ng}h', *[max(-32768, min(32767, a)) for a in advs])
        out += b'\x00' * ng          # empty RECT (nbits=0) per glyph, as in the original
        cs = set(codes)
        kern = [k for k in f['kern'] if k[0] in cs and k[1] in cs]
        out += struct.pack('<H', len(kern))
        for a, b_, adj in kern:
            out += struct.pack('<HHh', a, b_, adj) if (f['flags'] & 0x04) else struct.pack('<BBh', a, b_, adj)
    out += f['tail']
    return bytes(out), f['name'], len(f['codes']), ng

ARABIC_FONTS = (b'suite_medium\x00', b'suite_extra_bold\x00')

def rebuild_gfx(gfx, regular, bold, target_len=None, fonts=ARABIC_FONTS):
    out = bytearray(gfx[:8 + (5 + 4 * (gfx[8] >> 3) + 7) // 8 + 4])
    log = []
    for code, st, pos, ln in iter_tags(gfx):
        body = gfx[pos:pos + ln]
        if code == 75:
            nm = parse_font3(body)['name']
            if fonts is None or nm in fonts:
                body, name, n0, n1 = rebuild_font_tag(body, regular, bold, pad_to=ln if fonts is not None else None)
                log.append((name, n0, n1, ln, len(body)))
        if len(body) == ln:
            out += gfx[st:pos]          # keep the original tag header bytes
        elif len(body) < 0x3f and code != 75:
            out += struct.pack('<H', (code << 6) | len(body))
        else:
            out += struct.pack('<HI', (code << 6) | 0x3f, len(body))
        out += body
        if code == 0: break
    if target_len is not None:
        if len(out) > target_len: raise ValueError(f'gfx grew: {len(out)} > {target_len}')
        out += b'\x00' * (target_len - len(out))
    struct.pack_into('<I', out, 4, len(out))
    return bytes(out), log
