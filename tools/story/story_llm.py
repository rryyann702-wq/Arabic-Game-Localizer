"""Translate the story dialogue pieces with the local LLM (Ollama aya-expanse:8b).
- pieces = sentence units of the English strings that have no Arabic yet (no ~tokens~ inside)
- cache: llm_story_cache.json (resumable, saved every few batches)
- pauses automatically while the game is running (GPU memory) and unloads the model
"""
import sys, os, json, re, time, threading, urllib.request, subprocess, pickle
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from story_common import *
import mt
from translate_all import norm_piece

OUT = os.path.join(WS, 'llm_story_cache.json')
LOG = os.path.join(WS, 'llm_progress.txt')
MODEL = 'aya-expanse:8b'
URL = 'http://127.0.0.1:11434/api/chat'

SYSTEM = """أنت مترجم محترف لتعريب ألعاب الفيديو من الإنجليزية إلى العربية.
تترجم سطور حوار القصة والمهمات من لعبة عالم مفتوح حديثة عن الجريمة تدور في ولاية أمريكية مشمسة.
القواعد:
- ترجم المعنى والنبرة لا الكلمات حرفيًا؛ العامية الإنجليزية تُترجم إلى عربية فصحى سهلة وطبيعية كما في الألعاب المعرّبة.
- كن موجزًا قدر الإمكان دون فقدان المعنى (مساحة الترجمة محدودة).
- الشتائم تُترجم بمكافئ عربي مناسب مخفف (مثل: تبًا، اللعنة، يا حقير).
- أسماء الأشخاص تُكتب بالعربية (مثال: Jason=جيسون، Lucia=لوسيا، Daniel=دانيال). أسماء العلامات التجارية والسيارات والأسلحة والمحطات تبقى بالإنجليزية.
- الأرقام والرموز تبقى كما هي. لا تضف تشكيلًا. لا تضف شرحًا.
- عبارة "In Spanish:" تُترجم إلى "بالإسبانية:" ثم تُترجم الجملة.
أعد JSON فقط بالشكل {"1": "...", "2": "..."} بنفس الأرقام."""

_lock = threading.Lock()
paused = [False]

def game_running():
    try:
        out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq larp.exe', '/NH'], capture_output=True, text=True,
                             creationflags=0x08000000).stdout.lower()
        return 'larp.exe' in out
    except Exception:
        return False

def unload():
    try:
        body = json.dumps({'model': MODEL, 'keep_alive': 0}).encode()
        urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:11434/api/generate', body,
                                                      {'Content-Type': 'application/json'}), timeout=60).read()
    except Exception:
        pass

def watcher(stop):
    was = None
    while not stop.is_set():
        g = game_running()
        if g != was:
            paused[0] = g
            if g:
                log('game running -> paused, model unloaded'); unload()
            elif was is not None:
                log('game closed -> resuming')
            was = g
        stop.wait(10)

def log(m):
    line = time.strftime('%H:%M:%S ') + m
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf8') as f: f.write(line + '\n')

def ask(lines):
    user = '\n'.join(f'{i + 1}. {l}' for i, l in enumerate(lines))
    body = {'model': MODEL, 'stream': False, 'format': 'json', 'keep_alive': '30m',
            'options': {'temperature': 0.2, 'num_ctx': 4096, 'num_predict': 120 + 70 * len(lines),
                        'repeat_penalty': 1.15},
            'messages': [{'role': 'system', 'content': SYSTEM},
                         {'role': 'user', 'content': 'ترجم السطور التالية:\n' + user}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as r:
        content = json.loads(r.read())['message']['content']
    data = json.loads(content)
    out = {}
    for i, l in enumerate(lines):
        v = data.get(str(i + 1))
        if isinstance(v, str) and v.strip():
            out[l] = v.strip()
    return out

def pieces_todo():
    ov = pickle.load(open(os.path.join(WS, 'overlap.pkl'), 'rb'))
    freq = Counter(); first = {}
    for n, e in enumerate(ov['need']):
        for t, p in mt.split_units(e.decode('utf8', 'replace')):
            if t:
                q = norm_piece(p); freq[q] += 1; first.setdefault(q, n)
    return sorted(freq, key=lambda p: (-freq[p], first[p]))

def ensure_server():
    for _ in range(30):
        try:
            urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=5).read(); return True
        except Exception:
            try:
                subprocess.Popen([os.path.expandvars(r'%LOCALAPPDATA%\Programs\Ollama\ollama.exe'), 'serve'],
                                 creationflags=0x08000000, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
            time.sleep(5)
    return False

def main(batch=20, workers=int(os.environ.get('STORY_WORKERS', '4'))):
    if not ensure_server(): log('ollama server not reachable'); sys.exit(3)
    cache = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {}
    pieces = pieces_todo()
    todo = [p for p in pieces if p not in cache]
    batches = [todo[i:i + batch] for i in range(0, len(todo), batch)]
    log(f'pieces {len(pieces)} cached {len(pieces) - len(todo)} todo {len(todo)} batches {len(batches)}')
    stop = threading.Event(); th = threading.Thread(target=watcher, args=(stop,), daemon=True); th.start()
    t0 = time.time(); done = [0]; work_t = [0.0]
    def save():
        json.dump(cache, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False); os.replace(OUT + '.tmp', OUT)
    def run(b, top=True):
        for attempt in range(2):
            while paused[0]: time.sleep(5)
            try:
                ts = time.time(); res = ask(b)
                with _lock:
                    cache.update(res); work_t[0] += time.time() - ts
                    if not top: return
                    done[0] += 1
                    if done[0] % 50 == 0:
                        save()
                        rate = done[0] / max(1e-6, time.time() - t0)
                        log(f'{done[0]}/{len(batches)} batches, pieces cached {len(cache)}, '
                            f'eta {(len(batches) - done[0]) / max(rate, 1e-6) / 60:.0f} min (while game closed)')
                return
            except Exception as e:
                time.sleep(3)
        # a batch that keeps failing (runaway output, bad JSON): split it so one bad line can't block the rest
        if len(b) > 1:
            run(b[:len(b) // 2], False); run(b[len(b) // 2:], False)
        if top:
            with _lock: done[0] += 1
    with ThreadPoolExecutor(workers) as ex: list(ex.map(run, batches))
    save(); stop.set()
    log(f'done: {done[0]}/{len(batches)} batches, cache {len(cache)}')

if __name__ == '__main__':
    main()
