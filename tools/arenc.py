"""Arabic -> in-game encoding for the host (Korean) text slot.

Pipeline for one string (logical Arabic with engine ~tokens~):
  split into segments at ~n~ / ~sl:..~ (kept in logical order)
  each segment: parse into items (chars / content tokens) carrying style state,
  shape Arabic (presentation forms), resolve bidi (base RTL) into visual order,
  re-emit style tokens at state changes, map presentation forms to private
  2-byte codepoints that exist in the patched Korean fonts.
"""
import re
from arabic_reshaper import ArabicReshaper
from arabic_reshaper import reshaper_config as _rc

_cfg = {k: False for k in _rc.default_config if k.startswith('ARABIC LIGATURE') or k == 'RIAL SIGN'}
_cfg.update({'delete_harakat': True, 'delete_tatweel': False, 'support_ligatures': True,
             'ARABIC LIGATURE LAM WITH ALEF': True,
             'ARABIC LIGATURE LAM WITH ALEF WITH HAMZA ABOVE': True,
             'ARABIC LIGATURE LAM WITH ALEF WITH HAMZA BELOW': True,
             'ARABIC LIGATURE LAM WITH ALEF WITH MADDA ABOVE': True})
RESHAPER = ArabicReshaper(configuration=_cfg)

# ---- private codepoint pool (2-byte UTF-8, caseless, spacing letters) ----
def _pool():
    p = list(range(0x0620, 0x064B)) + [0x066E, 0x066F] + list(range(0x0671, 0x06D4)) + [0x06D5, 0x06EE, 0x06EF, 0x06FA, 0x06FB, 0x06FC, 0x06FF]
    p += list(range(0x0750, 0x0780))
    p += [0x0710] + list(range(0x0712, 0x0730)) + [0x074D, 0x074E, 0x074F]
    p += list(range(0x0780, 0x07A6)) + [0x07B1]
    p += list(range(0x07CA, 0x07EB))
    p += list(range(0x05D0, 0x05EB)) + [0x05EF, 0x05F0, 0x05F1, 0x05F2]
    return p
POOL = _pool()
KEEP = {0x060C: 0x060C, 0x061B: 0x061B, 0x061F: 0x061F}   # Arabic comma, semicolon, question mark keep own code
# presentation forms (FE70..FEFC) + tatweel
PF = [c for c in range(0xFE80, 0xFEFD)] + [0x0640]
SINGLE = {}          # glyph source char -> private code
_free = [c for c in POOL if c not in KEEP]
for c in PF:
    SINGLE[c] = _free.pop(0)
BIGRAM_CODES = _free  # remaining codes for pair glyphs
BIGRAMS = {}          # (codeL, codeR) visual pair -> private code  (filled by load_bigrams)

def load_bigrams(pairs):
    BIGRAMS.clear()
    for i, pr in enumerate(pairs[:len(BIGRAM_CODES)]):
        BIGRAMS[tuple(pr)] = BIGRAM_CODES[i]

# ---- tokens ----
TOK = re.compile(r'~[^~\s]{1,80}~')
SEG = re.compile(r'(~n~|~sl:[^~]*~)')
COLOR_SHORT = set('rgbyopcmuvwhleda')  # single-letter style codes (b handled as toggle)
def tok_kind(t):
    b = t[1:-1]
    if b == 'b': return 'toggle_b'
    if b == 's': return 'reset'
    if b in ('case_lower', 'case_upper', 'case_title'): return 'case_on'
    if b == 'case_end': return 'case_off'
    if (len(b) == 1 and b in COLOR_SHORT) or b.startswith('COLOR_') or b.startswith('HUD_COLOUR'):
        return 'color'
    return 'content'

ARABIC_RE = re.compile(r'[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]')
MIRROR = {'(': ')', ')': '(', '[': ']', ']': '[', '{': '}', '}': '{', '<': '>', '>': '<', '\u00ab': '\u00bb', '\u00bb': '\u00ab'}
ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')

def _cls(ch):
    o = ord(ch)
    if 0x0600 <= o <= 0x06FF or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF:
        if ch in '،؛؟': return 'N'
        return 'R'
    if ch.isalpha() or ch.isdigit(): return 'L'
    return 'N'

def _segment_visual(seg):
    """seg: logical text without ~n~/~sl~. returns visual string with tokens."""
    # 1. parse into items with style state
    items = []   # (kind, value, state)  kind: 'c' char / 't' content token
    color = None; bold = False; case = None
    pos = 0
    text_chunks = []
    for m in TOK.finditer(seg):
        if m.start() > pos: text_chunks.append(('x', seg[pos:m.start()]))
        text_chunks.append(('t', m.group()))
        pos = m.end()
    if pos < len(seg): text_chunks.append(('x', seg[pos:]))
    # shape: join consecutive text chunks separated only by style tokens, so words keep joining
    for kind, val in text_chunks:
        if kind == 't':
            k = tok_kind(val)
            if k == 'toggle_b': bold = not bold
            elif k == 'reset': color = None
            elif k == 'color': color = val
            elif k == 'case_on': case = val
            elif k == 'case_off': case = None
            else: items.append(('t', val, (color, bold, case)))
        else:
            for ch in val: items.append(('c', ch, (color, bold, case)))
    # shaping across style-token boundaries: build string of chars only, reshape, map back 1:1 where possible
    chars = [i for i, it in enumerate(items) if it[0] == 'c']
    # reshape per run of consecutive char items (content tokens break joining)
    runs = []; cur = []
    for i, it in enumerate(items):
        if it[0] == 'c': cur.append(i)
        else:
            if cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    new_items = []
    run_start = {r[0]: r for r in runs}
    i = 0
    while i < len(items):
        if i in run_start:
            r = run_start[i]
            txt = ''.join(items[j][1] for j in r).translate(ARABIC_DIGITS)
            if ARABIC_RE.search(txt):
                shaped = RESHAPER.reshape(txt)
                # map styles: reshape may shrink (lam-alef, harakat). align by greedy walk on original indices
                st = [items[j][2] for j in r]
                if len(shaped) == len(txt):
                    for ch, s in zip(shaped, st): new_items.append(('c', ch, s))
                else:
                    # fall back: assign style of nearest original position proportionally
                    for k, ch in enumerate(shaped):
                        new_items.append(('c', ch, st[min(len(st) - 1, k * len(st) // max(1, len(shaped)))]))
            else:
                for j in r: new_items.append(('c', txt[j - r[0]], items[j][2]))
            i = r[-1] + 1
        else:
            new_items.append(items[i]); i += 1
    items = new_items
    # 2. bidi classes
    cls = []
    for kind, val, st in items:
        cls.append('L' if kind == 't' else _cls(val))
    # resolve neutrals: between two L (ignoring other neutrals) -> L, else R
    n = len(cls)
    res = cls[:]
    i = 0
    while i < n:
        if cls[i] == 'N':
            j = i
            while j < n and cls[j] == 'N': j += 1
            left = cls[i - 1] if i > 0 else 'R'
            right = cls[j] if j < n else 'R'
            v = 'L' if (left == 'L' and right == 'L') else 'R'
            for k in range(i, j): res[k] = v
            i = j
        else: i += 1
    # 3. visual order: reverse all, then re-reverse L runs
    order = list(range(n))[::-1]
    vis = [items[k] for k in order]; vcls = [res[k] for k in order]
    out = []; i = 0
    while i < n:
        if vcls[i] == 'L':
            j = i
            while j < n and vcls[j] == 'L': j += 1
            out.extend(vis[i:j][::-1]); i = j
        else:
            kind, val, st = vis[i]
            if kind == 'c' and val in MIRROR: val = MIRROR[val]
            out.append((kind, val, st)); i += 1
    # 4. emit with style transitions
    s = []; cc = None; cb = False; ccase = None
    for kind, val, (color, bold, case) in out:
        if case != ccase:
            if ccase is not None: s.append('~case_end~')
            if case is not None: s.append(case)
            ccase = case
        if color != cc:
            s.append(color if color else '~s~'); cc = color
        if bold != cb:
            s.append('~b~'); cb = bold
        s.append(val)
    if cb: s.append('~b~')
    if cc is not None: s.append('~s~')
    if ccase is not None: s.append('~case_end~')
    return ''.join(s)

def to_private(vis):
    """map presentation forms in a visual string to private codes, then apply bigram glyphs"""
    out = []
    for ch in vis:
        o = ord(ch)
        if o in SINGLE: out.append(chr(SINGLE[o]))
        elif o in KEEP: out.append(ch)
        elif 0x0600 <= o <= 0x06FF or 0xFB50 <= o <= 0xFEFF:
            continue   # unsupported Arabic char (harakat etc.) -> drop
        else: out.append(ch)
    if BIGRAMS:
        res = []; i = 0
        while i < len(out):
            if i + 1 < len(out):
                pr = (ord(out[i]), ord(out[i + 1]))
                if pr in BIGRAMS:
                    res.append(chr(BIGRAMS[pr])); i += 2; continue
            res.append(out[i]); i += 1
        out = res
    return ''.join(out)

WRAP = 50   # max visible chars per line for long Arabic text (engine wraps left-to-right otherwise)

def _visible_len(s):
    return len(TOK.sub('#', s))

def _wrap(seg):
    """split a logical segment into lines of <= WRAP visible chars at spaces (Arabic text only)."""
    if _visible_len(seg) <= WRAP + 4 or not ARABIC_RE.search(seg): return [seg]
    words = seg.split(' ')
    lines, cur = [], ''
    for w in words:
        cand = (cur + ' ' + w) if cur else w
        if cur and _visible_len(cand) > WRAP:
            lines.append(cur); cur = w
        else: cur = cand
    if cur: lines.append(cur)
    # avoid a tiny last line
    if len(lines) > 1 and _visible_len(lines[-1]) < 8:
        last = lines.pop()
        lines[-1] = lines[-1] + ' ' + last
    return lines

def encode(logical, wrap=True):
    parts = SEG.split(logical)
    out = []
    for p in parts:
        if SEG.fullmatch(p) or not p: out.append(p)
        else:
            lines = _wrap(p) if wrap else [p]
            out.append('~n~'.join(_segment_visual(l) for l in lines))
    return ''.join(out)

def encode_game(logical):
    return to_private(encode(logical))

# reverse map for previews
INV = {v: k for k, v in SINGLE.items()}
def preview(game_str):
    inv_bi = {v: k for k, v in BIGRAMS.items()}
    o = []
    for ch in game_str:
        c = ord(ch)
        if c in inv_bi:
            for x in inv_bi[c]: o.append(chr(INV.get(x, x)))
        elif c in INV: o.append(chr(INV[c]))
        else: o.append(ch)
    return ''.join(o)
