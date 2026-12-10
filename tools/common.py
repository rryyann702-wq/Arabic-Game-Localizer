"""Shared settings and helpers.

Configuration (environment variables):
  AGL_WORKSPACE  working folder for intermediate data (default: the repository folder)
  AGL_ORIGINAL   path to an untouched copy of the original data archive (never modified)
  AGL_GAME_FILE  path to the archive inside the game folder (install target)
"""
import zlib, struct, re, os

W = os.environ.get('AGL_WORKSPACE', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BACKUP = os.environ.get('AGL_ORIGINAL', os.path.join(W, 'original', 'data.rpf'))
GAME = os.environ.get('AGL_GAME_FILE', '')

# offsets of the per-language text archives inside the supported build of the data archive
LANGS = {'american': 0x011de000, 'brazilian': 0x01c2e000, 'chinesesimp': 0x026e3000, 'chinesetrad': 0x031bb000,
         'french': 0x03ca2000, 'german': 0x04751000, 'italian': 0x05230000, 'japanese': 0x05cac000,
         'korean': 0x066f7000, 'mexican': 0x07200000, 'polish': 0x07cac000, 'russian': 0x0878d000,
         'spanish': 0x09326000}
KR_LEN = 0xB09000   # length of the host-language (Korean slot) text archive

def carve(d, minlen=1):
    """find every complete zlib stream in d -> [(offset, compressed_len, inflated_bytes)]"""
    out = []; i = 0; n = len(d)
    while i < n - 2:
        if d[i] == 0x78 and d[i + 1] in (1, 0x5e, 0x9c, 0xda):
            try:
                o = zlib.decompressobj(); ch = o.decompress(d[i:]); used = n - i - len(o.unused_data)
                if o.eof and len(ch) >= minlen:
                    out.append((i, used, ch)); i += max(1, used); continue
            except Exception:
                pass
        i += 1
    return out

def hd(b, base=0, maxlen=512):
    out = []
    for i in range(0, min(len(b), maxlen), 16):
        row = b[i:i + 16]
        out.append(f"{base + i:08x}  {' '.join(f'{x:02x}' for x in row):<48}  {''.join(chr(x) if 32 <= x < 127 else '.' for x in row)}")
    return "\n".join(out)
