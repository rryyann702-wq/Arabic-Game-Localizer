"""Is the limit compressed size? Compare zlib size of a table's strings: Korean vs Arabic with/without bigrams."""
import sys, os, json, pickle, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import arenc

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
per = pickle.load(open(os.path.join(W, 'tm', 'per_resource.pkl'), 'rb'))
K = per['korean']
logical = json.load(open(os.path.join(W, 'tm', 'arabic_logical.json'), encoding='utf8'))
big = json.load(open(os.path.join(W, 'tm', 'bigrams.json')))
for ri in map(int, sys.argv[1:]):
    ks = b'\0'.join(K[ri].values())
    res = {}
    for name, bg in (('bigram', big), ('nobigram', [])):
        arenc.load_bigrams(bg)
        parts = []
        for h, v in K[ri].items():
            a = logical.get(f'{ri}:{h:08x}')
            parts.append(arenc.encode_game(a).encode('utf8') if a else v)
        s = b'\0'.join(parts)
        res[name] = (len(s), len(zlib.compress(s, 9)))
    print(ri, 'korean', (len(ks), len(zlib.compress(ks, 9))), res)
