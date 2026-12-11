"""Build the Arabic story text archive (host slot) at exact original chunk sizes.

Sources per string (paired by key inside the same table):
  1. exact English match in the main archive's installed Arabic (already encoded) -> reused as is
  2. LLM translation (llm_story_cache.json, logical Arabic) -> encoded with the installed bigram set
  3. otherwise the English original (readable with the installed fonts); a string is never empty
Output: story_korean_arabic.bin + story_build_report.json
"""
import sys, os, json, pickle, re, time, hashlib, zlib
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
import build, arenc, mt
from translate_all import norm_piece
from final_build_head import translate_one

TOKS = re.compile(r'~[^~\s]{1,80}~')
OUT = os.environ.get('STORY_OUT', os.path.join(WS, 'story_korean_arabic.bin'))

def tokens_ok(e, a):
    return sorted(TOKS.findall(e)) == sorted(TOKS.findall(a))

def load_llm():
    p = os.path.join(WS, 'llm_story_cache.json')
    if not os.path.exists(p): return {}
    out = {}
    AR = re.compile('[؀-ۿ]')
    for k, t in json.load(open(p, encoding='utf8')).items():
        t = t.replace('ـ', '').strip()
        if not AR.search(t) or '~' in t: continue
        if len(k) > 20 and len(t) < 0.3 * len(k): continue
        if len(t) > 2.2 * len(k) + 10: continue
        out[k] = t
    return out

def main():
    t0 = time.time()
    ov = pickle.load(open(os.path.join(WS, 'overlap.pkl'), 'rb'))
    en2ar = ov['en2ar']
    llm = load_llm()
    arenc.load_bigrams(json.load(open(os.path.join(WS, 'bigrams_installed.json'))))
    kr_arc = open(ORIG_KR, 'rb').read(); en_arc = open(ORIG_EN, 'rb').read()
    KR = resources_of(kr_arc); EN = resources_of(en_arc)
    assert len(KR) == len(EN) == 1228, (len(KR), len(EN))
    stats = Counter(); tr = {}; memo = {}
    for ri, (rk, re_) in enumerate(zip(KR, EN)):
        tk = table(rk['data']); te = table(re_['data'])
        if tk is None or te is None: continue
        for h, ks in tk.items():
            if not HANG.search(ks): continue
            e = te.get(h, b'')
            stats['hangul_slots'] += 1
            if not e.strip():
                tr[(ri, h)] = (b' ', None, None); stats['no_english'] += 1; continue
            if e in en2ar:
                tr[(ri, h)] = (en2ar[e], e, None); stats['reused_main_archive'] += 1; continue
            if e not in memo:
                es = e.decode('utf8', 'replace')
                a, how = translate_one(es, {}, llm, Counter())
                if a is not None and not tokens_ok(es, a): a, how = None, 'token_mismatch'
                memo[e] = arenc.encode_game(a).encode('utf8') if a is not None else None
                if a is None: stats['why_' + how] += 1
            g = memo[e]
            if g is not None:
                tr[(ri, h)] = (g, e, None); stats['llm'] += 1
            else:
                tr[(ri, h)] = (e, e, None); stats['english_pending'] += 1
    print(dict(stats), round(time.time() - t0), flush=True)
    build.resources = lambda n: (kr_arc, KR)
    import story_buildtext
    ta, bst = story_buildtext.build_text(tr, log=lambda m: None)
    mode = bst.pop('mode', {})
    assert len(ta) == len(kr_arc)
    open(OUT, 'wb').write(ta)
    rep = {'source_stats': dict(stats), 'build': {k: v for k, v in bst.items() if k != 'overflow'},
           'overflow': bst['overflow'], 'sha256': hashlib.sha256(ta).hexdigest(), 'seconds': round(time.time() - t0)}
    json.dump(rep, open(OUT + '.report.json' if os.environ.get('STORY_OUT') else os.path.join(WS, 'story_build_report.json'), 'w'), indent=1, default=str)
    print(json.dumps(rep, indent=1, default=str), flush=True)

if __name__ == '__main__':
    main()
