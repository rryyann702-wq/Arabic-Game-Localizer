import os
import sys, struct
WS = os.environ.get("AGL_WORKSPACE", os.getcwd())  # working folder (see README)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
f=open(BACKUP,'rb')
for name in ['american','korean']:
    off=LANGS[name]
    f.seek(off); h=f.read(0x40)
    print(name, h[:4], [hex(x) for x in struct.unpack_from('<12I',h,4)])
f.seek(LANGS['american']); 
# determine american length = next archive start
starts=sorted(LANGS.values())
for name,off in LANGS.items():
    i=starts.index(off)
    ln=(starts[i+1]-off) if i+1<len(starts) else None
    print(name,hex(off),hex(ln) if ln else None)
for name in ['american','korean']:
    off=LANGS[name]; i=starts.index(off); ln=starts[i+1]-off
    f.seek(off); open(rf"{WS}\extract\{name}.rpf",'wb').write(f.read(ln))
