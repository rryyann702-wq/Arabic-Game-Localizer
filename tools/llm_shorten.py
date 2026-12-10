"""Concise rewrites for pieces of strings that don't fit their table (they currently end up blank/English).
Input: tm/shorten_jobs.json (English strings). Output: tm/llm_short.json {english_piece: concise_arabic}."""
import sys, os, json, re, time, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt
from translate_all import norm_piece

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(W, 'tm', 'llm_short.json')
URL = 'http://127.0.0.1:11434/api/chat'
MODEL = 'aya-expanse:8b'
AR = re.compile('[\u0600-\u06FF]')

SYSTEM = """أنت محرر ترجمة ترجمات حوار لعبة فيديو إلى العربية. المساحة على الشاشة محدودة جدًا.
لكل سطر تُعطى: الجملة الإنجليزية الأصلية، وترجمتها الحالية، والحد الأقصى لعدد الأحرف.
اكتب ترجمة عربية فصحى سهلة أقصر لا تتجاوز الحد، تحافظ على المعنى الأساسي والنبرة.
احذف الحشو والتكرار وأدوات الربط غير الضرورية، واستخدم كلمات أقصر. لا تضف تشكيلًا ولا شرحًا.
أسماء العلامات التجارية تبقى بالإنجليزية، والأرقام كما هي.
أعد JSON فقط بالشكل {"1": "...", "2": "..."} بنفس الأرقام."""

_lock = threading.Lock()

def ask(items):
    lines = [f'{i + 1}. EN: {e}\n   الحالية: {a}\n   الحد: {n} حرفًا' for i, (e, a, n) in enumerate(items)]
    body = {'model': MODEL, 'stream': False, 'format': 'json',
            'options': {'temperature': 0.2, 'num_ctx': 4096},
            'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': '\n'.join(lines)}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=600) as r:
        data = json.loads(json.loads(r.read())['message']['content'])
    out = {}
    for i, (e, a, n) in enumerate(items):
        v = data.get(str(i + 1))
        if isinstance(v, str):
            v = v.replace('ـ', '').strip()
            if AR.search(v) and len(v) < len(a) and '~' not in v and len(v) >= 0.25 * len(a):
                out[e] = v
    return out

def main():
    jobs = json.load(open(os.path.join(W, 'tm', 'shorten_jobs.json'), encoding='utf8'))
    best = json.load(open(os.path.join(W, 'tm', 'mt_cache.json'), encoding='utf8'))
    best.update(json.load(open(os.path.join(W, 'tm', 'mt_short.json'), encoding='utf8')))
    best.update(json.load(open(os.path.join(W, 'tm', 'llm_cache.json'), encoding='utf8')))
    cache = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {}
    items = {}
    for e in jobs:
        for t, p in mt.split_units(e):
            if not t: continue
            p = norm_piece(p)
            a = best.get(p)
            if not a or p in cache or p in items or len(a) < 8: continue
            items[p] = (p, a, max(3, int(len(a) * 0.6)))
    todo = sorted(items.values(), key=lambda x: -len(x[1]))
    B = 25
    batches = [todo[i:i + B] for i in range(0, len(todo), B)]
    print('pieces', len(todo), 'batches', len(batches), flush=True)
    t0 = time.time(); done = [0]
    def run(b):
        for _ in range(3):
            try:
                res = ask(b)
                with _lock:
                    cache.update(res); done[0] += 1
                    if done[0] % 40 == 0:
                        json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False)
                        os.replace(OUT + '.tmp', OUT)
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
