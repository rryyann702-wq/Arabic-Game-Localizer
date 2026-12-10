"""Compare Arabic glyphs in the suite fonts of several data.rpf builds: count, tiny (empty) shapes."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import carve
from gfxfont import iter_tags, parse_font3
import build

for path in sys.argv[1:]:
    with open(path, 'rb') as f:
        f.seek(build.FONT_ARCH); fa = f.read(build.FONT_ARCH_LEN)
    gfx = b''.join(c for o, u, c in carve(fa, 1) if o >= build.KFONT_START)
    print('==', os.path.basename(path))
    for code, st, pos, ln in iter_tags(gfx):
        if code == 75:
            ft = parse_font3(gfx[pos:pos + ln])
            if b'suite' not in ft['name']: continue
            ar = [(c, len(s)) for c, s in zip(ft['codes'], ft['shapes']) if 0x0600 <= c <= 0x07FF]
            tiny = [hex(c) for c, l in ar if l <= 4]
            print(ft['name'], 'glyphs', len(ft['codes']), 'arabic', len(ar), 'empty', len(tiny), tiny[:12])
        if code == 0: break
