"""Strings whose Arabic is far too short for their English source (broken), per table."""
import sys, os, pickle, json, re
from collections import Counter
WS = os.environ.get("AGL_WORKSPACE", os.getcwd())  # working folder (see README)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diff_builds import load

B = load(sys.argv[1])
per = pickle.load(open(rf"{WS}\tm\per_resource.pkl", 'rb'))
E, K = per['american'], per['korean']
logical = json.load(open(rf"{WS}\tm\arabic_logical.json", encoding='utf8'))
TOK = re.compile(rb'~[^~]*~')
bad = Counter(); ex = []
for (ri, h), s in B.items():
    e = E[ri].get(h, b'')
    el = len(TOK.sub(b'', e))
    sl = len(TOK.sub(b'', s).decode('utf8', 'replace'))
    if el > 40 and s.strip() and sl < 0.12 * el:
        bad[ri] += 1
        if len(ex) < 8: ex.append((ri, hex(h), e[:70], s[:40], len(K[ri].get(h, b'')), logical.get(f'{ri}:{h:08x}', '')[:50]))
print('tiny strings', sum(bad.values()), bad.most_common(10))
for x in ex: print(x)
