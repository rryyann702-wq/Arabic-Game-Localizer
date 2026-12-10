"""Compose Arabic for every Korean slot, QA it, build data.rpf (Korean slot = Arabic)."""
import sys, os, json, pickle, re, time, html
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mt, arenc, build
from translate_all import norm_piece

W = os.environ.get("AGL_WORKSPACE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HANG = re.compile('[\uac00-\ud7a3\u3131-\u318e]')
AR = re.compile('[\u0600-\u06FF]')
LAT = re.compile('[A-Za-z]')

def load_glossary():
    g = {}
    for f in ('ui_core.json', 'ui_settings.json', 'ui_barks.json', 'ui_extra.json'):
        p = os.path.join(W, 'tm', f)
        if os.path.exists(p): g.update(json.load(open(p, encoding='utf8')))
    return g

def arabic_punct(s):
    # Arabic punctuation next to Arabic letters; keep ASCII inside tokens / numbers
    parts = re.split(r'(~[^~\s]{1,80}~)', s)
    out = []
    for p in parts:
        if p.startswith('~') and p.endswith('~') and len(p) > 2: out.append(p); continue
        p = re.sub(r'(?<=[\u0600-\u06FF\s])\?', '؟', p)
        p = re.sub(r'(?<=[\u0600-\u06FF]),', '،', p)
        p = re.sub(r'(?<=[\u0600-\u06FF]);', '؛', p)
        p = p.replace('&quot;', '"').replace('&amp;', '&').replace('&#39;', "'")
        p = re.sub(r'\s{2,}', ' ', p)
        out.append(p)
    return ''.join(out)

def translate_one(e, gloss, cache, stats):
    if e in gloss: stats['glossary'] += 1; return gloss[e], 'glossary'
    m = re.match(r'^(~[^~]+~)?In Spanish: (.*)$', e, re.S)
    if m and m.group(2) in gloss:
        stats['glossary'] += 1; return (m.group(1) or '') + 'بالإسبانية: ' + gloss[m.group(2)], 'glossary'
    units = mt.split_units(e)
    out = []
    for is_text, p in units:
        if not is_text: out.append(p); continue
        if p in gloss: out.append(gloss[p]); continue
        t = cache.get(norm_piece(p))
        if t is None: return None, 'missing'
        # QA per piece
        pl = len(LAT.findall(p)); al = len(AR.findall(t))
        if pl >= 3 and al == 0: return None, 'untranslated'
        if pl >= 25 and al < 0.3 * pl: return None, 'truncated'
        if re.search(r'(\b\w+\b)(\s+\1\b){3,}', t): return None, 'repetition'
        out.append(t)
    stats['mt'] += 1
    s = ''.join(out)
    s = s.replace('In Spanish:', 'بالإسبانية:')
    return arabic_punct(s), 'mt'

