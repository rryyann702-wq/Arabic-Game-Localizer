"""Pick strings in overflowing tables whose Arabic is longer than the Korean original; write budgets."""
import sys, os, json, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arenc

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    rep = json.load(open(os.path.join(W, 'build', 'untrans_report.json'), encoding='utf8'))
    bad = {x['ri'] for x in rep['tables'] if x['cnt'].get('blank', 0) + x['cnt'].get('eng_overflow', 0) > 0}
    per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
    K, E = per['korean'], per['american']
    logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
    arenc.load_bigrams(json.load(open(os.path.join(W, 'tm', 'bigrams.json'))))
    jobs = {}
    over_bytes = 0
    for key, a in logical.items():
        ri, h = key.split(':'); ri = int(ri); h = int(h, 16)
        if ri not in bad: continue
        kb = len(K[ri][h]); ab = len(arenc.encode_game(a).encode('utf8'))
        if ab <= kb: continue
        e = E[ri][h].decode('utf8')
        over_bytes += ab - kb
        # budget in Arabic letters: roughly 1.6 bytes per letter after bigrams; keep it a bit under Korean size
        budget = max(4, int(kb / 1.7))
        if e not in jobs or budget < jobs[e]['budget']:
            jobs[e] = {'budget': budget, 'cur': a}
    print('strings over korean size in bad tables:', sum(1 for _ in jobs), 'excess bytes', over_bytes)
    json.dump(jobs, open(os.path.join(W, 'tm', 'shorten_jobs.json'), 'w', encoding='utf8'), ensure_ascii=False)

if __name__ == '__main__':
    main()
