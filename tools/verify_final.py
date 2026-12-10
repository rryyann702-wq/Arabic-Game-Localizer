"""Verify the final data.rpf: English untouched, no Hangul left, tokens intact, counts."""
import sys, os, json, pickle, re, hashlib, zlib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BACKUP, LANGS, carve
from strtab import parse, strings
import build

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FINAL = os.path.join(W, 'build', 'data.rpf.final')
HANG = re.compile(rb'(?:\xea[\xb0-\xbf]|[\xeb\xec][\x80-\xbf]|\xed[\x80-\x9e])[\x80-\xbf]')
TOK = re.compile(rb'~[^~\s]{1,80}~')

def main():
    a = open(BACKUP, 'rb').read(); b = open(FINAL, 'rb').read()
    rep = {}
    rep['size_same'] = len(a) == len(b)
    en0, en1 = LANGS['american'], LANGS['american'] + 0xA50000
    rep['english_archive_identical'] = a[en0:en1] == b[en0:en1]
    regs = [(LANGS['korean'], LANGS['korean'] + 0xB09000), (build.FONT_ARCH, build.FONT_ARCH + build.FONT_ARCH_LEN)]
    rep['outside_korean_and_font_identical'] = (a[:regs[0][0]] == b[:regs[0][0]] and
        a[regs[0][1]:regs[1][0]] == b[regs[0][1]:regs[1][0]] and a[regs[1][1]:] == b[regs[1][1]:])
    other = {k: v for k, v in LANGS.items() if k not in ('korean',)}
    rep['other_languages_identical'] = all(a[v:v + 0xA00000] == b[v:v + 0xA00000] for v in other.values())
    # parse the new Korean archive
    kr = b[regs[0][0]:regs[0][1]]
    streams = carve(kr, 1)
    res = []
    for o, u, c in streams:
        if c[0x10:0x14] == b'0DRP' or not res: res.append(bytearray(c))
        else: res[-1] += c
    per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
    E = per['american']
    tot = 0; hang = 0; tokbad = 0; empty = 0; english = 0; arabic = 0; samples = []
    for ri, c in enumerate(res):
        c = bytes(c); ds = parse(c)
        if ds is None: continue
        recs, keys, _ = strings(c, ds)
        for (g, cb, k16), (idx, lo, e48) in keys.items():
            pass
        ki = build.key_index(c, ds)
        for h, i in ki.items():
            s = recs[i][4]; tot += 1
            if HANG.search(s): hang += 1; samples.append(s.decode('utf8', 'replace')[:60]); continue
            e = E[ri].get(h, b'')
            if s in (b'', b' ') and e: empty += 1
            elif s == e: english += 1
            else: arabic += 1
            if s.strip() and e and sorted(set(TOK.findall(s)) - {b'~n~', b'~b~', b'~s~'}) != sorted(set(TOK.findall(e)) - {b'~n~', b'~b~', b'~s~'}):
                tokbad += 1
    rep.update(total_strings=tot, still_korean=hang, arabic_or_translated=arabic, english_same_as_source=english,
               empty_subtitles=empty, token_mismatch=tokbad, korean_samples=samples[:10])
    rep['sha256'] = hashlib.sha256(b).hexdigest()
    json.dump(rep, open(os.path.join(W, 'build', 'verify_report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
