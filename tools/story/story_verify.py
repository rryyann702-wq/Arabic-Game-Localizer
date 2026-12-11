"""Verify a built story host-slot archive against the original: same chunk layout, every chunk
inflates, same inflated sizes, every table parses with the same keys, no Hangul left."""
import sys, os, json, zlib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *

def verify(new_path):
    a = open(ORIG_KR, 'rb').read(); b = open(new_path, 'rb').read()
    rep = {'same_size': len(a) == len(b)}
    ra = resources_of(a)
    bad_chunks = 0; tables_ok = 0; key_mismatch = 0; hang = 0; arab = 0; eng = 0; blank = 0; tot = 0
    for r in ra:
        data = bytearray()
        for off, used, ln in r['chunks']:
            try:
                o = zlib.decompressobj(); ch = o.decompress(b[off:off + used])
                if not o.eof or len(ch) != ln or o.unused_data: bad_chunks += 1
                data += ch
            except zlib.error:
                bad_chunks += 1
        t0 = table(r['data']); t1 = table(data) if len(data) == len(r['data']) else None
        if t0 is None: continue
        if t1 is None or set(t0) != set(t1): key_mismatch += 1; continue
        tables_ok += 1
        for h, s in t1.items():
            tot += 1
            if HANG.search(s): hang += 1
            elif ARB.search(s): arab += 1
            elif s.strip() == b'': blank += 1
            else: eng += 1
    # bytes outside chunks must be identical
    mask = bytearray(len(a))
    for r in ra:
        for off, used, ln in r['chunks']: mask[off:off + used] = b'\1' * used
    outside_same = all(a[i] == b[i] for i in range(len(a)) if not mask[i]) if len(a) == len(b) else False
    rep.update(resources=len(ra), bad_chunks=bad_chunks, tables_ok=tables_ok, key_mismatch=key_mismatch,
               strings=tot, arabic=arab, english=eng, blank=blank, hangul_left=hang, outside_chunks_identical=outside_same)
    rep['ok'] = (rep['same_size'] and bad_chunks == 0 and key_mismatch == 0 and outside_same)
    return rep

if __name__ == '__main__':
    r = verify(sys.argv[1] if len(sys.argv) > 1 else os.path.join(WS, 'story_korean_arabic.bin'))
    print(json.dumps(r, indent=1))
    json.dump(r, open(os.path.join(WS, 'story_verify_report.json'), 'w'), indent=1)
