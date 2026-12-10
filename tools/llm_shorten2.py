"""Deeper concise pass, dialogue tables only (tables that still have blank subtitles).
Rewrites the current shortest Arabic of every piece in those tables to ~half length.
Output: tm/llm_short2.json {english_piece: arabic}."""
import sys, os, json, re, time, threading, pickle
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt
import llm_shorten as L
from translate_all import norm_piece

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(W, 'tm', 'llm_short2.json')
L.SYSTEM = """أنت محرر ترجمات حوار لعبة فيديو بالعربية. المساحة على الشاشة ضيقة جدًا.
لكل سطر: الجملة الإنجليزية، وترجمتها الحالية، والحد الأقصى لعدد الأحرف.
اكتب أقصر ترجمة عربية فصحى سهلة تنقل الفكرة الأساسية والنبرة، ولا تتجاوز الحد.
احذف التفاصيل الثانوية والحشو والتكرار، واختر أقصر الكلمات. لا تضف تشكيلًا ولا شرحًا.
لا تكتب عدد الأحرف ولا أي ملاحظة. أسماء العلامات التجارية بالإنجليزية والأرقام كما هي.
أعد JSON فقط بالشكل {"1": "...", "2": "..."} بنفس الأرقام."""

def clean(t):
    t = re.sub(r'\s*[\(\[]?\s*[\d٠-٩]+\s*(?:حرف|أحرف|letters?|chars?)[^\)\]]*[\)\]]?\s*$', '', t).strip()
    return re.sub(r'\s*\(\s*$', '', t).strip().rstrip('،,').strip()

def main():
    rep = json.load(open(os.path.join(W, 'build', 'untrans_report.json'), encoding='utf8'))
    tabs = {x['ri'] for x in rep['tables'] if x['cnt'].get('blank', 0) > 0}
    per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
    E = per['american']
    best = json.load(open(os.path.join(W, 'tm', 'mt_cache.json'), encoding='utf8'))
    best.update(json.load(open(os.path.join(W, 'tm', 'mt_short.json'), encoding='utf8')))
    best.update(json.load(open(os.path.join(W, 'tm', 'llm_cache.json'), encoding='utf8')))
    for p, t in json.load(open(os.path.join(W, 'tm', 'llm_short.json'), encoding='utf8')).items():
        t = clean(t)
        if L.AR.search(t) and 'حرف' not in t: best[p] = t
    cache = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {}
    items = {}
    for ri in tabs:
        for h, e in E[ri].items():
            for t, p in mt.split_units(e.decode('utf8', 'replace')):
                if not t: continue
                p = norm_piece(p); a = best.get(p)
                if not a or p in cache or p in items or len(a) < 12: continue
                items[p] = (p, a, max(6, int(len(a) * 0.5)))
    todo = sorted(items.values(), key=lambda x: -len(x[1]))
    batches = [todo[i:i + 25] for i in range(0, len(todo), 25)]
    print('tables', len(tabs), 'pieces', len(todo), 'batches', len(batches), flush=True)
    if '--count' in sys.argv: return
    t0 = time.time(); done = [0]; lock = threading.Lock()
    def run(b):
        for _ in range(3):
            try:
                res = L.ask(b)
                with lock:
                    for k, v in res.items():
                        v = clean(v)
                        if L.AR.search(v) and 'حرف' not in v: cache[k] = v
                    done[0] += 1
                    if done[0] % 40 == 0:
                        json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT)
                        el = time.time() - t0
                        print(f'{done[0]}/{len(batches)} {el:.0f}s eta {el / done[0] * (len(batches) - done[0]) / 60:.0f}min', flush=True)
                return
            except Exception:
                time.sleep(2)
    with ThreadPoolExecutor(8) as ex: list(ex.map(run, batches))
    json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT)
    print('done', len(cache), flush=True)

if __name__ == '__main__':
    main()
