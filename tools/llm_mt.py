"""English -> Arabic game localization with a local LLM served by Ollama (aya-expanse:8b).
Pieces come from mt.split_units (no ~tokens~ inside). Batches of numbered lines, JSON answer.
Output cache: tm/llm_cache.json (resumable)."""
import sys, os, json, re, time, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(W, 'tm', 'llm_cache.json')
MODEL = os.environ.get('LLM_MODEL', 'aya-expanse:8b')
URL = 'http://127.0.0.1:11434/api/chat'
AR = re.compile('[\u0600-\u06FF]')

SYSTEM = """أنت مترجم محترف لتعريب ألعاب الفيديو من الإنجليزية إلى العربية.
تترجم سطور الحوار والنصوص من لعبة فيديو (اضبط هذا الوصف حسب اللعبة المستهدفة).
القواعد:
- ترجم المعنى والنبرة لا الكلمات حرفيًا؛ العامية الإنجليزية تُترجم إلى عربية فصحى سهلة وطبيعية كما في الألعاب المعرّبة.
- كن موجزًا قدر الإمكان دون فقدان المعنى (المساحة محدودة).
- الشتائم تُترجم بمكافئ عربي مناسب مخفف (مثل: تبًا، اللعنة، يا حقير).
- أسماء الأشخاص تُكتب بالعربية (مثال: Daniel=دانيال، Sarah=سارة). أسماء العلامات التجارية والسيارات والأسلحة والمحطات تبقى بالإنجليزية.
- الأرقام والرموز تبقى كما هي. لا تضف تشكيلًا. لا تضف شرحًا.
- عبارة "In Spanish:" تُترجم إلى "بالإسبانية:" ثم تُترجم الجملة.
أعد JSON فقط بالشكل {"1": "...", "2": "..."} بنفس الأرقام."""

_lock = threading.Lock()

def ask(lines):
    user = '\n'.join(f'{i + 1}. {l}' for i, l in enumerate(lines))
    body = {'model': MODEL, 'stream': False, 'format': 'json',
            'options': {'temperature': 0.2, 'num_ctx': 4096},
            'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': 'ترجم السطور التالية:\n' + user}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=600) as r:
        content = json.loads(r.read())['message']['content']
    data = json.loads(content)
    out = {}
    for i, l in enumerate(lines):
        v = data.get(str(i + 1))
        if isinstance(v, str) and v.strip():
            out[l] = v.strip()
    return out

def translate(pieces, batch=20, workers=4, log_every=50, cache=None, save=True):
    cache = cache if cache is not None else (json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {})
    todo = [p for p in pieces if p not in cache]
    batches = [todo[i:i + batch] for i in range(0, len(todo), batch)]
    t0 = time.time(); done = [0]
    def run(b):
        for attempt in range(3):
            try:
                res = ask(b)
                with _lock:
                    cache.update(res); done[0] += 1
                    if done[0] % log_every == 0:
                        if save:
                            json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False)
                            os.replace(OUT + '.tmp', OUT)
                        el = time.time() - t0
                        print(f'{done[0]}/{len(batches)} batches {el:.0f}s eta {el / done[0] * (len(batches) - done[0]) / 60:.0f}min', flush=True)
                return
            except Exception as e:
                time.sleep(2)
    with ThreadPoolExecutor(workers) as ex: list(ex.map(run, batches))
    if save:
        json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT)
    return cache

def main():
    """translate every MT piece (dialogue + text) not covered by the hand glossary"""
    import pickle, mt
    from collections import Counter
    from translate_all import norm_piece
    base = json.load(open(os.path.join(W, 'tm', 'mt_cache.json'), encoding='utf8'))
    out = pickle.load(open(os.path.join(W, 'tm', 'pairs_raw.pkl'), 'rb'))
    kr, en = out['korean'], out['american']; kr.pop('_dupconf', None); en.pop('_dupconf', None)
    hang = re.compile('[\uac00-\ud7a3]')
    freq = Counter()
    for h, (ri, s) in kr.items():
        if h in en and hang.search(s.decode('utf8', 'replace')):
            for t, p in mt.split_units(en[h][1].decode('utf8', 'replace')):
                if t: freq[norm_piece(p)] += 1
    pieces = sorted(base, key=lambda p: (-freq[p], len(p)))
    translate(pieces, batch=int(os.environ.get('LLM_BATCH', 20)), workers=int(os.environ.get('LLM_WORKERS', 4)))

if __name__ == '__main__':
    main()
