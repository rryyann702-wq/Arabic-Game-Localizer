"""Final build, per-table pairing (v2).
- every Korean string is paired with the English string of the SAME table (14 keys collide across tables)
- two Arabic candidates per string: best (LLM > Argos-short > Argos) and shortest valid
- a translation whose ~tokens~ differ from the English source is rejected
- nothing is ever written empty: overflow -> shorter Arabic -> English (short labels) or a single space
"""
import sys, os, json, pickle, re, time
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_build_head import *          # helpers: load_glossary, translate_one, arabic_punct, AR, HANG ...
import arenc, build, mt
from translate_all import norm_piece

TOKS = re.compile(r'~[^~\s]{1,80}~')

def load_caches():
    base = json.load(open(os.path.join(W, 'tm', 'mt_cache.json'), encoding='utf8'))
    short = json.load(open(os.path.join(W, 'tm', 'mt_short.json'), encoding='utf8'))
    llm = {}
    lp = os.path.join(W, 'tm', 'llm_cache.json')
    if os.path.exists(lp):
        for p, t in json.load(open(lp, encoding='utf8')).items():
            t = t.replace('ـ', '').strip()
            if not AR.search(t): continue
            if len(p) > 20 and len(t) < 0.3 * len(p): continue
            if len(t) > 2.2 * len(p) + 10: continue
            if '~' in t: continue
            llm[p] = t
    best = dict(base); best.update(short); best.update(llm)
    sp = os.path.join(W, 'tm', 'llm_short.json' if not os.environ.get('NO_CONCISE') else 'none.json')
    concise = {}
    if os.path.exists(sp):
        for p, t in json.load(open(sp, encoding='utf8')).items():
            # the model sometimes appends the letter budget, e.g. "(30 حرفًا)" -> strip it
            t = re.sub(r'\s*[\(\[]?\s*[\d٠-٩]+\s*(?:حرف|أحرف|letters?|chars?)[^\)\]]*[\)\]]?\s*$', '', t).strip()
            t = re.sub(r'\s*\(\s*$', '', t).strip().rstrip('،,').strip().rstrip('،,').strip()
            if not AR.search(t) or 'حرف' in t and 'حرف' not in best.get(p, ''): continue
            concise[p] = t
    sp2 = os.path.join(W, 'tm', 'llm_short2.json' if not os.environ.get('NO_CONCISE') else 'none.json')
    if os.path.exists(sp2):       # deeper dialogue pass: keep whichever concise version is shorter
        for p, t in json.load(open(sp2, encoding='utf8')).items():
            if AR.search(t) and (p not in concise or len(t) < len(concise[p])): concise[p] = t
    sp2 = os.path.join(W, 'tm', 'llm_short2.json' if not os.environ.get('NO_CONCISE') else 'none.json')
    if os.path.exists(sp2):       # deeper dialogue pass: keep whichever concise version is shorter
        for p, t in json.load(open(sp2, encoding='utf8')).items():
            if AR.search(t) and (p not in concise or len(t) < len(concise[p])): concise[p] = t
    shortest = {}
    for p in base:
        c = [x for x in (concise.get(p), llm.get(p), short.get(p), base.get(p)) if x and AR.search(x)]
        shortest[p] = min(c, key=lambda x: len(x.encode())) if c else base[p]
    return best, shortest, len(llm)

def tokens_ok(e, a):
    return sorted(TOKS.findall(e)) == sorted(TOKS.findall(a))

def main():
    t0 = time.time()
    per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
    K, E = per['korean'], per['american']
    best, shortest, nllm = load_caches()
    print('LLM entries usable', nllm, flush=True)
    gloss = load_glossary()
    stats = Counter()
    logical = {}; logical_s = {}; fallback = {}
    memo = {}
    for ri, tab in enumerate(K):
        for h, ks in tab.items():
            if not HANG.search(ks.decode('utf8', 'replace')): continue
            stats['korean_slots_with_hangul'] += 1
            e = E[ri].get(h, b'').decode('utf8', 'replace')
            if not e:
                fallback[(ri, h)] = 'no_english_source'; continue
            if e not in memo:
                a, how = translate_one(e, gloss, best, stats)
                b_, _ = translate_one(e, gloss, shortest, Counter())
                if a is not None and not tokens_ok(e, a): a, how = None, 'token_mismatch'
                if b_ is not None and not tokens_ok(e, b_): b_ = None
                memo[e] = (a, how, b_)
            a, how, b_ = memo[e]
            if a is None:
                fallback[(ri, h)] = how
                if b_ is not None: a = b_
            if a is not None:
                logical[(ri, h)] = a
                logical_s[(ri, h)] = b_ if b_ is not None else a
    stats['translated'] = len(logical)
    stats.update(Counter('fallback_' + v for (k, v) in fallback.items() if k not in logical))
    print(dict(stats), flush=True)
    # bigram glyphs from the real corpus
    arenc.load_bigrams([])
    codes = set(arenc.SINGLE.values()); pc = Counter()
    for a in set(logical.values()):
        s = arenc.encode_game(a)
        for x, y in zip(s, s[1:]):
            if ord(x) in codes and ord(y) in codes: pc[(ord(x), ord(y))] += 1
    top = [list(p) for p, _ in pc.most_common(len(arenc.BIGRAM_CODES))]
    fixed = os.path.join(W, 'tm', 'bigrams_fixed.json')   # the bigram set of the known-good font
    if os.path.exists(fixed) and not os.environ.get('NO_CONCISE'):
        top = json.load(open(fixed))
        print('using fixed bigram set (known-good font)', flush=True)
    json.dump(top, open(os.path.join(W, 'tm', 'bigrams.json'), 'w'))
    if os.environ.get('BIGRAMS_ONLY'):
        json.dump(top, open(fixed, 'w')); print('wrote', fixed); return
    arenc.load_bigrams(top)
    tr = {}
    for ri, tab in enumerate(K):
        for h, ks in tab.items():
            if not HANG.search(ks.decode('utf8', 'replace')): continue
            e = E[ri].get(h, b'')
            if (ri, h) in logical:
                g1 = arenc.encode_game(logical[(ri, h)]).encode('utf8')
                g2 = arenc.encode_game(logical_s[(ri, h)]).encode('utf8')
                tr[(ri, h)] = (g1, e or None, g2 if len(g2) < len(g1) else None)
            elif e:
                tr[(ri, h)] = (e, e, None)          # untranslatable -> English original
            else:
                tr[(ri, h)] = (b' ', None, None)    # no source at all: never leave Korean boxes
    json.dump({f'{ri}:{h:08x}': a for (ri, h), a in logical.items()},
              open(os.path.join(W, 'tm', 'arabic_logical.json'), 'w', encoding='utf8'), ensure_ascii=False)
    print('encoded', len(tr), round(time.time() - t0), flush=True)
    ta, bst = build.build_text(tr, log=lambda m: None)
    bst.pop('mode', None)
    print('text build', {k: v for k, v in bst.items() if k != 'overflow'}, 'overflow', bst['overflow'], round(time.time() - t0), flush=True)
    fa = build.build_font()
    hsh = build.assemble(ta, fa, os.path.join(W, 'build', 'data.rpf.final'))
    print('sha', hsh, round(time.time() - t0), flush=True)
    json.dump({'stats': dict(stats), 'build': bst, 'sha256': hsh},
              open(os.path.join(W, 'build', 'final_report.json'), 'w'), indent=1, default=str)

if __name__ == '__main__':
    main()
