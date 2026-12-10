"""Per-table byte budget: Korean bytes vs Arabic best/shortest bytes (encoded), for a few tables."""
import sys, os, json, pickle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arenc
import final_main

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
K, E = per['korean'], per['american']
logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
arenc.load_bigrams(json.load(open(os.path.join(W, 'tm', 'bigrams.json'))))
for ri in map(int, sys.argv[1:]):
    kb = sum(len(v) for v in K[ri].values())
    eb = sum(len(v) for v in E[ri].values())
    ab = 0; n = 0; ac = 0
    for h in K[ri]:
        a = logical.get(f'{ri}:{h:08x}')
        if a is None: ab += len(K[ri][h]); continue
        g = arenc.encode_game(a); ab += len(g.encode('utf8')); ac += len(g); n += 1
    print(f'table {ri}: korean {kb} B, english {eb} B, arabic {ab} B ({ab / kb:.2f}x korean), arabic glyphs {ac}, strings {n}')
