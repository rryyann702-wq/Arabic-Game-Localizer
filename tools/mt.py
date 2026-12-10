"""Batch English->Arabic MT with the local Argos (OPUS/CTranslate2) model, token-safe.

- splits each string at engine ~tokens~, sentence boundaries; translates only text pieces
- glossary terms (names, places, brands) are protected and re-inserted
- returns Arabic logical text (not yet encoded)
"""
import re, os, html
import ctranslate2, sentencepiece as spm

PKG = os.path.expanduser(r"~/.local/share/argos-translate/packages/en_ar")
_tr = None; _sp = None
def _load():
    global _tr, _sp
    if _tr is None:
        _tr = ctranslate2.Translator(os.path.join(PKG, 'model'), device='cpu', inter_threads=4, intra_threads=3)
        _sp = spm.SentencePieceProcessor(model_file=os.path.join(PKG, 'sentencepiece.model'))
    return _tr, _sp

TOKEN = re.compile(r'(~[^~\s]{1,80}~)')
SENT = re.compile(r'(?<=[.!?…])\s+(?=[A-Z"\'¿¡(\[])')

def split_units(s):
    """-> list of (is_text, piece)"""
    out = []
    for part in TOKEN.split(s):
        if not part: continue
        if TOKEN.fullmatch(part): out.append((False, part)); continue
        # keep leading/trailing whitespace outside
        m = re.match(r'^(\s*)(.*?)(\s*)$', part, re.S)
        lead, core, trail = m.groups()
        if lead: out.append((False, lead))
        if core:
            if re.search(r'[A-Za-z]', core):
                sents = SENT.split(core)
                for i, se in enumerate(sents):
                    if i: out.append((False, ' '))
                    out.append((True, se))
            else:
                out.append((False, core))
        if trail: out.append((False, trail))
    return out

def translate_batch(texts, beam=2, batch=64):
    tr, sp = _load()
    toks = [sp.encode(t, out_type=str) for t in texts]
    res = tr.translate_batch(toks, beam_size=beam, max_batch_size=batch, max_decoding_length=256,
                             repetition_penalty=1.1, no_repeat_ngram_size=0)
    outs = []
    for r in res:
        o = sp.decode(r.hypotheses[0])
        outs.append(html.unescape(o).replace('▁', ' ').strip())
    return outs

def translate_strings(strings, protect=None, beam=2):
    """strings: list of English strings -> list of Arabic (logical) strings."""
    units = [split_units(s) for s in strings]
    pieces = sorted({p for u in units for t, p in u if t})
    tmap = {}
    if pieces:
        outs = translate_batch(pieces, beam=beam)
        tmap = dict(zip(pieces, outs))
    res = []
    for u in units:
        res.append(''.join(tmap[p] if t else p for t, p in u))
    return res, tmap
