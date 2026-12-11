"""Concise Arabic rewrites for story lines in tables whose fixed compressed size overflows.
Works per sentence piece (the same pieces as the translation, so ~sl:..~ timing tokens and other
~codes~ stay outside the model's text and are re-inserted unchanged).
Reads a build's per-line modes (story_mp.py out.bin.modes.pkl); for every table that had to turn lines
into English or blank, picks its longest Arabic lines until their length is MARGIN x the deficit, and asks
the local model for a shorter Arabic version of every piece of those lines.
Output cache: llm_story_short_pieces.json {english piece: concise arabic}.
Usage: python story_shorten.py modes.pkl [margin]
"""
import sys, os, json, re, time, threading, pickle, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
import story_llm as SL
import story_build as SB
import mt
from translate_all import norm_piece

OUT = os.path.join(WS, 'llm_story_short_pieces.json')
LOG = os.path.join(WS, 'short_progress.txt')

SYSTEM = """أنت محرر ترجمات (سبتايتل) لألعاب الفيديو. المساحة ضيقة جدًا فيجب اختصار كل ترجمة بشدة.
القواعد:
- أعد كتابة الترجمة العربية بأقل عدد من الكلمات مع إبقاء المعنى الأساسي فقط.
- احذف: لقد، قد، فقط، حقًا، جدًا، الخاص بي/بك (استعمل الضمير المتصل)، التكرار، أدوات التعجب غير الضرورية.
- لا تضف أي معنى غير موجود في الإنجليزي. إذا كانت الترجمة الحالية لا تطابق الإنجليزي فترجم الإنجليزي.
- أسماء الأشخاص بالعربية (Jason=جيسون، Lucia=لوسيا). أسماء العلامات التجارية والسيارات تبقى بالإنجليزية.
- يجب ألا يتجاوز عدد الكلمات الرقم المحدد [كلمات≤N].
أمثلة:
الإنجليزي: I never got my smoothie... even though I paid.
الحالية: لم أحصل على عصير سموثي أبدًا... على الرغم من أنني دفعت ثمنه.
المختصرة: لم آخذ عصيري رغم أني دفعت.
الإنجليزي: I rigged my rowing machine, it's a game changer.
الحالية: لقد عدلت آلة التجديف الخاصة بي، إنه تغيير جذري.
المختصرة: عدّلت آلة تجديفي، فرق كبير.
أعد JSON فقط بالشكل {"1": "...", "2": "..."} بنفس الأرقام."""

def log(m):
    line = time.strftime('%H:%M:%S ') + m
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf8') as f: f.write(line + '\n')

def ask(items):
    parts = []
    for n, (p, cur, lim) in enumerate(items, 1):
        s = f'{n}. [كلمات≤{lim}]\n   الإنجليزي: {p}'
        if cur: s += f'\n   الحالية: {cur}'
        parts.append(s)
    body = {'model': SL.MODEL, 'stream': False, 'format': 'json', 'keep_alive': '30m',
            'options': {'temperature': 0.2, 'num_ctx': 4096, 'num_predict': 100 + 50 * len(items), 'repeat_penalty': 1.15},
            'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': 'اختصر:\n' + '\n'.join(parts)}]}
    req = urllib.request.Request(SL.URL, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as r:
        data = json.loads(json.loads(r.read())['message']['content'])
    out = {}
    for n, (p, cur, lim) in enumerate(items, 1):
        v = data.get(str(n))
        if isinstance(v, str) and v.strip(): out[p] = v.strip()
    return out

def select(modes_path, margin):
    modes = pickle.load(open(modes_path, 'rb'))
    kr_arc, KR, tr, _ = SB.prepare()
    bad = {'blank_subtitle', 'english_fallback', 'english'}
    deficit = Counter(); lines = defaultdict(list)
    for (ri, h), m in modes.items():
        v = tr.get((ri, h))
        if v is None: continue
        a, e, s = v
        is_ar = e is not None and a != e and a.strip()
        if not is_ar: continue
        if m in bad: deficit[ri] += len(a)
        lines[ri].append((len(a), e))
    want = {}
    for ri, d in deficit.items():
        acc = 0
        for ln, e in sorted(lines[ri], reverse=True):
            if acc >= margin * d: break
            acc += ln; want[e] = max(want.get(e, 0), ln)
    log(f'tables with overflow {len(deficit)}, deficit bytes {sum(deficit.values())}, lines {len(want)}')
    return want

def main(modes_path, margin=3.2, batch=10, workers=int(os.environ.get('STORY_WORKERS', '6'))):
    if not SL.ensure_server(): log('ollama not reachable'); sys.exit(3)
    want = select(modes_path, margin)
    cache = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {}
    llm = SB.load_llm()
    prio = {}
    for e, ln in want.items():
        for t, p in mt.split_units(e.decode('utf8', 'replace')):
            if not t: continue
            q = norm_piece(p)
            if q in cache or (len(q) < 12 and q in llm): continue
            prio[q] = max(prio.get(q, 0), ln)
    items = []
    for q in sorted(prio, key=lambda q: (-prio[q], -len(q))):
        cur = llm.get(q)
        lim = max(2, round(len(cur.split()) * 0.65)) if cur else max(2, round(len(q.split()) * 0.55))
        items.append((q, cur, lim))
    batches = [items[i:i + batch] for i in range(0, len(items), batch)]
    log(f'todo {len(items)} pieces, {len(batches)} batches (cached {len(cache)})')
    stop = threading.Event(); th = threading.Thread(target=SL.watcher, args=(stop,), daemon=True); th.start()
    lock = threading.Lock(); done = [0]; t0 = time.time()
    def save():
        json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT)
    def run(b, top=True):
        for attempt in range(2):
            while SL.paused[0]: time.sleep(5)
            try:
                res = ask(b)
                with lock:
                    cache.update(res)
                    if top:
                        done[0] += 1
                        if done[0] % 50 == 0:
                            save(); rate = done[0] / max(1e-6, time.time() - t0)
                            log(f'{done[0]}/{len(batches)} batches, short pieces {len(cache)}, eta {(len(batches) - done[0]) / max(rate, 1e-6) / 60:.0f} min')
                return
            except Exception:
                time.sleep(3)
        if len(b) > 1:
            run(b[:len(b) // 2], False); run(b[len(b) // 2:], False)
        if top:
            with lock: done[0] += 1
    with ThreadPoolExecutor(workers) as ex: list(ex.map(run, batches))
    save(); stop.set()
    log(f'done: {done[0]}/{len(batches)} batches, short pieces {len(cache)}')

if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 3.2)
