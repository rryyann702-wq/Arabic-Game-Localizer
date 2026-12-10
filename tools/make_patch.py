"""Build the distributable patch: changed regions of data.rpf (Korean text + font archive) + hashes."""
import sys, os, hashlib, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BACKUP, LANGS
import build

OUT = sys.argv[1]
GOOD = os.environ["AGL_PATCHED"]
regions = [('text', LANGS['korean'], 0xB09000), ('font', build.FONT_ARCH, build.FONT_ARCH_LEN)]
a = open(BACKUP, 'rb').read(); b = open(GOOD, 'rb').read()
assert len(a) == len(b)
# everything outside the two regions must be identical
mask = bytearray(b'\1') * 0
pos = 0
for _, o, l in sorted(regions, key=lambda x: x[1]):
    assert a[pos:o] == b[pos:o]; pos = o + l
assert a[pos:] == b[pos:]
os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
man = {'file_size': len(a), 'sha256_original_file': hashlib.sha256(a).hexdigest().upper(),
       'sha256_patched_file': hashlib.sha256(b).hexdigest().upper(), 'regions': []}
for name, o, l in regions:
    open(os.path.join(OUT, 'data', name + '.bin'), 'wb').write(b[o:o + l])
    man['regions'].append({'name': name, 'offset': o, 'length': l,
                           'sha256_original': hashlib.sha256(a[o:o + l]).hexdigest().upper(),
                           'sha256_arabic': hashlib.sha256(b[o:o + l]).hexdigest().upper()})
json.dump(man, open(os.path.join(OUT, 'data', 'manifest.json'), 'w'), indent=1)
shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locale_plugin", "ArabicLocale.asi"), os.path.join(OUT, 'data', 'ArabicLocale.asi'))
print(json.dumps(man, indent=1))
