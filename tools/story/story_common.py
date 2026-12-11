"""Shared helpers for the story-pack text archive (second text pack of the game)."""
import sys, os, re, struct, zlib, pickle
TOOLS = os.environ.get('LOCALIZER_TOOLS', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, TOOLS)
from common import LANGS, carve, KR_LEN
from strtab import parse, strings
from build import key_index

WS = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = os.environ.get('GAME_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'game'))
STORY = os.path.join(GAME_DIR, 'pack', 'story000', 'story000.rpf')
DATA = os.path.join(GAME_DIR, 'data.rpf')
STORY_SIZE = 20022508672
S_EN = 0x3578a8000; S_EN_LEN = 0x3581a5000 - 0x3578a8000
S_KR = 0x35c09f000; S_KR_LEN = 0x35c9e9000 - 0x35c09f000
ORIG_KR = os.path.join(WS, 'story_korean_original.bin')
ORIG_EN = os.path.join(WS, 'story_american.bin')
HANG = re.compile(rb'(?:\xea[\xb0-\xbf]|[\xeb\xec][\x80-\xbf]|\xed[\x80-\x9e])[\x80-\xbf]')
ARB = re.compile(rb'[\xd6-\xdf][\x80-\xbf]')

def resources_of(arc):
    """-> list of {'chunks': [(off, used, len)], 'data': bytearray}"""
    res = []
    for o, u, c in carve(arc, 1):
        if c[0x10:0x14] == b'0DRP' or not res:
            res.append({'chunks': [(o, u, len(c))], 'data': bytearray(c)})
        else:
            res[-1]['chunks'].append((o, u, len(c))); res[-1]['data'] += c
    return res

def table(c):
    c = bytes(c); ds = parse(c)
    if ds is None: return None
    recs, _, _ = strings(c, ds)
    return {h: recs[i][4] for h, i in key_index(c, ds).items()}

def read_region(path, off, ln):
    with open(path, 'rb') as f:
        f.seek(off); return f.read(ln)
