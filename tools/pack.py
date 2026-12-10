import os
"""Rebuild Korean text archive / font archive with exact-size zlib chunks."""
import struct, zlib, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zopfli.zlib as zz
from strtab import parse, T_REC, T_HM, T_BLOB, P

def _pad_prefix(n):
    """bytes of non-final empty deflate blocks totalling exactly n bytes (byte aligned at end)."""
    if n == 0: return b''
    # options: k fixed-empty blocks + one empty stored block
    def one(k):
        bits = []
        for _ in range(k): bits += [0, 1, 0] + [0] * 7   # BFINAL=0, BTYPE=01 (LSB first: 1,0), EOB code 0000000
        bits += [0, 0, 0]  # BFINAL=0 BTYPE=00
        while len(bits) % 8: bits.append(0)
        by = bytearray()
        for i in range(0, len(bits), 8):
            v = 0
            for j, bt in enumerate(bits[i:i + 8]): v |= bt << j
            by.append(v)
        return bytes(by) + b'\x00\x00\xff\xff'
    sizes = {}
    for k in range(0, 12):
        b = one(k); sizes.setdefault(len(b), b)
    # dynamic programming over combinations
    best = {0: b''}
    for total in range(1, n + 1):
        for L, b in sizes.items():
            if total - L in best:
                best[total] = best[total - L] + b; break
    if n not in best: return None
    return best[n]

def exact_zlib(data, target, iters=15):
    """zlib stream that inflates to `data` and is exactly `target` bytes long."""
    tries = []
    for it in ([iters, iters * 2, 5, 40] if iters else [0]):
        if it:
            raw = zz.compress(data, numiterations=it)[2:-4]
        else:
            co = zlib.compressobj(9, zlib.DEFLATED, -15, 9); raw = co.compress(data) + co.flush()
        tries.append(raw)
        n = target - 2 - 4 - len(raw)
        if n < 0: continue
        pad = _pad_prefix(n)
        if pad is None: continue
        out = b'\x78\xda' + pad + raw + struct.pack('>I', zlib.adler32(data) & 0xffffffff)
        assert len(out) == target
        assert zlib.decompress(out) == data
        return out
    raise ValueError(f'does not fit: best {min(len(t) for t in tries) + 6} > {target}')

def quick_size(data):
    co = zlib.compressobj(9, zlib.DEFLATED, -15, 9); return len(co.compress(data) + co.flush()) + 6

# ---------- text resources ----------
def known_intervals(c, descs):
    iv = [(0, 0x60)]
    for t, sz, ptr, at in descs:
        iv.append((at, at + 16))
        if t != T_BLOB: iv.append((ptr, ptr + sz))
    for off in (0x08, 0x28, 0x30, 0x40):
        v = struct.unpack_from('<Q', c, off)[0]
        if v: iv.append((P(v), P(v) + 16))
    return sorted(iv)

def rebuild_resource(c, new_strings, dedup=True):
    """c: full inflated resource bytes; new_strings: {record_index: bytes} replacements.
    Re-lays out all strings into the blob regions, updates record offsets and blob sizes.
    dedup=True: identical strings share one copy, laid out in original blob order (compresses best);
    dedup=False: one copy per record, in record order (fallback layout)."""
    c = bytearray(c)
    descs = parse(bytes(c))
    rec = [d for d in descs if d[0] == T_REC][0]
    blobs = [(i, d) for i, d in enumerate(descs) if d[0] == T_BLOB]
    nrec = rec[1] // 16
    # current strings
    cur = []; orig_pos = []
    for i in range(nrec):
        b = struct.unpack_from('<Q', c, rec[2] + 16 * i + 8)[0]
        d = descs[(b & 0xf) - 1]
        st = d[2] + (b >> 20); en = c.find(b'\0', st)
        cur.append(bytes(c[st:en])); orig_pos.append(((b & 0xf), b >> 20, i))
    for i, s in new_strings.items(): cur[i] = s
    # regions: each blob region from its ptr to the next known interval start (or end of data)
    iv = known_intervals(bytes(c), descs)
    end_ptr = P(struct.unpack_from('<Q', c, 0x40)[0])
    regions = []
    for si, d in blobs:
        start = d[2]
        nxt = min([a for a, b in iv if a >= start + 1] + [len(c)])
        e0 = start + d[1]
        nz = next((k for k in range(e0, nxt) if c[k] != 0), nxt)
        cap = min(nz - start, 0xFFFFF)
        regions.append([si, start, cap])
    # layout units: (key, string). Keeping the original order keeps similar strings adjacent,
    # which matters because the compressed size of every chunk is fixed.
    if dedup:
        units = []; seen = set()
        for _, _, i in sorted(orig_pos):
            if cur[i] not in seen: seen.add(cur[i]); units.append((cur[i], cur[i]))
    else:
        units = [(i, cur[i]) for i in range(nrec)]
    fill = [0] * len(regions)
    place = {}
    for key, s in units:
        need = len(s) + 1
        for ri, (si, start, cap) in enumerate(regions):
            if fill[ri] + need <= cap:
                place[key] = (ri, fill[ri]); fill[ri] += need; break
        else:
            raise OverflowError(f'strings do not fit (need {sum(len(s) + 1 for _, s in units)}, cap {sum(r[2] for r in regions)})')
    # write blobs
    for ri, (si, start, cap) in enumerate(regions):
        c[start:start + cap] = b'\0' * cap
    for key, s in units:
        ri, off = place[key]
        st = regions[ri][1] + off
        c[st:st + len(s)] = s
    for ri, (si, start, cap) in enumerate(regions):
        struct.pack_into('<I', c, descs[si][3] + 4, fill[ri])
    # records
    for i in range(nrec):
        at = rec[2] + 16 * i + 8
        b = struct.unpack_from('<Q', c, at)[0]
        ri, off = place[cur[i] if dedup else i]
        si = regions[ri][0]
        nb = (off << 20) | (b & 0xFFFF0) | (si + 1)
        struct.pack_into('<Q', c, at, nb)
    return bytes(c), sum(fill), sum(r[2] for r in regions)

def capacity(c):
    descs = parse(bytes(c))
    blobs = [d for d in descs if d[0] == T_BLOB]
    iv = known_intervals(bytes(c), descs)
    tot = 0
    for d in blobs:
        nxt = min([a for a, b in iv if a >= d[2] + 1] + [len(c)])
        e0 = d[2] + d[1]
        nz = next((k for k in range(e0, nxt) if c[k] != 0), nxt)
        tot += min(nz - d[2], 0xFFFFF)
    return tot

def write_chunks(arch, chunks, data):
    """arch: bytearray of archive; chunks: [(off, used, inflated_len)]; data: new inflated bytes.
    Chunks whose inflated content is unchanged keep their original compressed bytes."""
    pos = 0
    for off, used, ln in chunks:
        part = data[pos:pos + ln]; pos += ln
        try:
            if zlib.decompress(bytes(arch[off:off + used])) == part: continue
        except zlib.error: pass
        arch[off:off + used] = exact_zlib(part, used)
    assert pos == len(data)
