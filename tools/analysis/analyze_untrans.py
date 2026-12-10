"""Which strings in the installed build are not Arabic, per table, with examples."""
import sys, os, json, pickle, re
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import LANGS, carve
from strtab import parse, strings
import build

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FINAL = os.path.join(W, 'build', 'data.rpf.final')
LAT = re.compile(rb'[A-Za-z]{3,}')

def main():
    b = open(FINAL, 'rb').read()
    kr = b[LANGS['korean']:LANGS['korean'] + 0xB09000]
    res = []
    for o, u, c in carve(kr, 1):
        if c[0x10:0x14] == b'0DRP' or not res: res.append(bytearray(c))
        else: res[-1] += c
    per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
    E = per['american']
    logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
    rows = []
    tot = Counter()
    for ri, c in enumerate(res):
        c = bytes(c); ds = parse(c)
        if ds is None: continue
        recs, _, _ = strings(c, ds)
        ki = build.key_index(c, ds)
        cnt = Counter(); ex = []
        for h, i in ki.items():
            s = recs[i][4]; e = E[ri].get(h, b'')
            if not e: continue
            cnt['all'] += 1
            has_tr = f'{ri}:{h:08x}' in logical
            if s == b' ' and e.strip():
                cnt['blank'] += 1
                if len(ex) < 3: ex.append(('BLANK', e[:90].decode('utf8', 'replace')))
            elif s == e and LAT.search(e):
                k = 'eng_overflow' if has_tr else 'eng_notrans'
                cnt[k] += 1
                if len(ex) < 6: ex.append((k, e[:90].decode('utf8', 'replace')))
        tot.update(cnt)
        bad = cnt['blank'] + cnt['eng_overflow'] + cnt['eng_notrans']
        if bad: rows.append((bad, ri, dict(cnt), ex))
    rows.sort(reverse=True)
    out = {'total': dict(tot), 'tables': [{'ri': ri, 'bad': bad, 'cnt': cnt, 'ex': ex} for bad, ri, cnt, ex in rows]}
    json.dump(out, open(os.path.join(W, 'build', 'untrans_report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(tot)
    print('tables with problems', len(rows))
    for bad, ri, cnt, ex in rows[:25]:
        print(ri, bad, cnt, ex[:2])

if __name__ == '__main__':
    main()
