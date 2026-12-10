import struct, zlib
BASE=0x50000000
T_REC=0xa8478889; T_HM=0x101; T_BLOB=0x10
def P(v): return v-BASE
def parse(c):
    if len(c)<0x60 or c[0x10:0x14]!=b'0DRP': return None
    n=struct.unpack_from('<H',c,0x4c)[0]
    off=P(struct.unpack_from('<Q',c,0x38)[0])
    descs=[]
    for i in range(n):
        t,sz,ptr=struct.unpack_from('<IIQ',c,off+16*i)
        descs.append([t,sz,P(ptr),off+16*i])
    return descs
def strings(c, descs=None):
    """returns dict: records list [(rec_off, sect_idx, str_off)], blobs, entries key->rec_index"""
    descs=descs or parse(c)
    if descs is None: return None
    recd=[d for d in descs if d[0]==T_REC]
    hms=[d for d in descs if d[0]==T_HM]
    if len(recd)!=1 or len(hms)!=1: return ('odd',descs)
    _,rsz,rptr,_=recd[0]
    recs=[]
    for i in range(rsz//16):
        a,b=struct.unpack_from('<QQ',c,rptr+16*i)
        sect=(b&0xf)-1; so=b>>20; mid=(b>>4)&0xffff
        dsc=descs[sect]
        st=dsc[2]+so; en=c.find(b'\0',st); lim=dsc[2]+dsc[1]
        en=en if 0<=en<=lim else lim; s=c[st:en]
        recs.append((rptr+16*i,sect,so,mid,s))
    _,hsz,hptr,_=hms[0]
    keys={}
    G=272
    for g in range(hsz//G):
        base=hptr+g*G
        ctrl=c[base:base+16]
        for j in range(16):
            if ctrl[j]<0x80:
                e=c[base+16+16*j: base+32+16*j]
                k16=struct.unpack_from('<H',e,2)[0]; v=struct.unpack_from('<Q',e,8)[0]
                keys[(g,ctrl[j],k16)]=(v>>24, v&0xffffff, e[4:8])
    return recs,keys,descs
