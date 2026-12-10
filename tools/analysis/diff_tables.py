"""Per-table count of changed strings between two builds + samples of changes."""
import sys, os, pickle
from collections import Counter
WS = os.environ.get("AGL_WORKSPACE", os.getcwd())  # working folder (see README)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diff_builds import load

A = load(sys.argv[1]); B = load(sys.argv[2])
per = pickle.load(open(rf"{WS}\tm\per_resource.pkl", 'rb'))
E = per['american']
ch = Counter(); tot = Counter(); samples = {}
for k, v in A.items():
    tot[k[0]] += 1
    if B.get(k) != v:
        ch[k[0]] += 1
        samples.setdefault(k[0], []).append(k)
print('changed strings', sum(ch.values()), 'tables', len(ch))
for ri, n in ch.most_common(12):
    print(ri, n, '/', tot[ri])
for ri, n in ch.most_common(3):
    for k in samples[ri][:3]:
        print(' EN', E[ri].get(k[1], b'')[:80])
        print(' A ', A[k][:80]); print(' B ', B[k][:80])
