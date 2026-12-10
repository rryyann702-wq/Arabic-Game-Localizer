"""Second MT pass: 4 hypotheses per piece, keep the shortest one that is still >= 75% of the best
hypothesis' length and contains Arabic. Writes tm/mt_short.json (resumable)."""
import sys, json, os, re, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt, html

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(W, 'tm', 'mt_short.json')
AR = re.compile('[\u0600-\u06FF]')

def main():
    base = json.load(open(os.path.join(W, 'tm', 'mt_cache.json'), encoding='utf8'))
    done = json.load(open(OUT, encoding='utf8')) if os.path.exists(OUT) else {}
    todo = sorted(p for p in base if p not in done)
    tr, sp = mt._load()
    print('todo', len(todo), flush=True)
    t0 = time.time(); B = 2000
    for i in range(0, len(todo), B):
        part = todo[i:i + B]
        toks = [sp.encode(t, out_type=str) for t in part]
        res = tr.translate_batch(toks, beam_size=4, num_hypotheses=4, max_batch_size=64,
                                 max_decoding_length=256, repetition_penalty=1.1)
        for p, r in zip(part, res):
            hyps = [html.unescape(sp.decode(h)).replace('\u2581', ' ').strip() for h in r.hypotheses]
            first = hyps[0]
            ok = [h for h in hyps if AR.search(h) and len(h) >= 0.75 * len(first)] or [first]
            done[p] = min(ok, key=len)
        if (i // B) % 10 == 9 or i + B >= len(todo):
            json.dump(done, open(OUT + '.tmp', 'w', encoding='utf8'), ensure_ascii=False)
            os.replace(OUT + '.tmp', OUT)
        print(f'{i + len(part)}/{len(todo)} {time.time() - t0:.0f}s', flush=True)

if __name__ == '__main__':
    main()
