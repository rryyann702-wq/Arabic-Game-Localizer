"""Machine-translate all English source strings that back Korean (Hangul) slots.
Writes tm/mt_cache.json : {english_piece: arabic}. Resumable."""
import sys, json, os, pickle, re, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.path.join(W, 'tm', 'mt_cache.json')

def norm_piece(p):
    """ALL-CAPS text translates badly: feed sentence case to the model."""
    letters = [c for c in p if c.isalpha()]
    if len(letters) >= 4 and all(c.isupper() for c in letters):
        return p.lower().capitalize()
    return p

def main():
    out = pickle.load(open(os.path.join(W, 'tm', 'pairs_raw.pkl'), 'rb'))
    kr, en = out['korean'], out['american']
    kr.pop('_dupconf', None); en.pop('_dupconf', None)
    hang = re.compile('[\uac00-\ud7a3\u3131-\u318e]')
    texts = set()
    for h, (ri, s) in kr.items():
        if h in en and hang.search(s.decode('utf8', 'replace')):
            texts.add(en[h][1].decode('utf8', 'replace'))
    pieces = set()
    for t in texts:
        for is_text, p in mt.split_units(t):
            if is_text: pieces.add(norm_piece(p))
    cache = json.load(open(CACHE, encoding='utf8')) if os.path.exists(CACHE) else {}
    todo = sorted(p for p in pieces if p not in cache)
    print('texts', len(texts), 'pieces', len(pieces), 'todo', len(todo), flush=True)
    B = 4000
    t0 = time.time()
    for i in range(0, len(todo), B):
        part = todo[i:i + B]
        res = mt.translate_batch(part, beam=2)
        cache.update(zip(part, res))
        if (i // B) % 5 == 4 or i + B >= len(todo):
            json.dump(cache, open(CACHE + '.tmp', 'w', encoding='utf8'), ensure_ascii=False)
            os.replace(CACHE + '.tmp', CACHE)
        print(f'{i + len(part)}/{len(todo)} {time.time() - t0:.0f}s', flush=True)

if __name__ == '__main__':
    main()
