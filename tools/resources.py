import os
import sys,pickle,zlib,struct
WS = os.environ.get("AGL_WORKSPACE", os.getcwd())  # working folder (see README)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from strtab import *
def resources(n):
    d=open(rf"{WS}\extract\{n}.rpf",'rb').read()
    S=pickle.load(open(rf"{WS}\extract\{n}_streams.pkl",'rb'))
    res=[]
    for i,(o,u,L) in enumerate(S):
        c=zlib.decompressobj().decompress(d[o:])
        if c[0x10:0x14]==b'0DRP' or not res:
            res.append({'chunks':[(o,u,len(c))],'data':bytearray(c)})
        else:
            res[-1]['chunks'].append((o,u,len(c))); res[-1]['data']+=c
    return d,res
