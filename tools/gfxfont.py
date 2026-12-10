import struct
class BitR:
    def __init__(s,b,p=0): s.b=b; s.p=p*8
    def u(s,n):
        v=0
        for _ in range(n):
            v=(v<<1)|((s.b[s.p>>3]>>(7-(s.p&7)))&1); s.p+=1
        return v
    def s_(s,n):
        v=s.u(n)
        if n and v&(1<<(n-1)): v-=1<<n
        return v
    def align(s): s.p=(s.p+7)&~7
    @property
    def byte(s): return s.p>>3
def read_rect(b,p):
    r=BitR(b,p); n=r.u(5); vals=[r.s_(n) for _ in range(4)]; r.align(); return vals,r.byte
def iter_tags(b):
    nbits=b[8]>>3; pos=8+(5+4*nbits+7)//8+4
    while pos<len(b):
        start=pos
        w=struct.unpack_from('<H',b,pos)[0]; pos+=2
        code=w>>6; ln=w&0x3f; longf=False
        if ln==0x3f: ln=struct.unpack_from('<I',b,pos)[0]; pos+=4; longf=True
        yield code,start,pos,ln
        if code==0: return
        pos+=ln
def parse_font3(body):
    f={}
    f['id'],f['flags'],f['lang'],nl=struct.unpack_from('<HBBB',body,0)
    f['name']=body[5:5+nl]; o=5+nl
    ng=struct.unpack_from('<H',body,o)[0]; o+=2
    wide=f['flags']&0x08; wc=f['flags']&0x04
    tbl=o
    if wide: offs=list(struct.unpack_from(f'<{ng}I',body,o)); o+=4*ng; cto=struct.unpack_from('<I',body,o)[0]; o+=4
    else: offs=list(struct.unpack_from(f'<{ng}H',body,o)); o+=2*ng; cto=struct.unpack_from('<H',body,o)[0]; o+=2
    shapes=[]
    for i in range(ng):
        a=tbl+offs[i]; e=tbl+(offs[i+1] if i+1<ng else cto); shapes.append(body[a:e])
    o=tbl+cto
    codes=list(struct.unpack_from(f'<{ng}H',body,o)); o+=2*ng
    f['codes']=codes; f['shapes']=shapes
    if f['flags']&0x80:
        f['ascent'],f['descent'],f['leading']=struct.unpack_from('<hhh',body,o); o+=6
        f['adv']=list(struct.unpack_from(f'<{ng}h',body,o)); o+=2*ng
        bounds=[]
        for i in range(ng):
            r,o=read_rect(body,o); bounds.append(r)
        f['bounds']=bounds
        kc=struct.unpack_from('<H',body,o)[0]; o+=2
        kern=[]
        for i in range(kc):
            if wc: a,b_,adj=struct.unpack_from('<HHh',body,o); o+=6
            else: a,b_,adj=struct.unpack_from('<BBh',body,o); o+=4
            kern.append((a,b_,adj))
        f['kern']=kern
    f['tail']=body[o:]
    return f
def decode_shape(s):
    r=BitR(s); nf=r.u(4); nl=r.u(4); recs=[]
    while True:
        if r.u(1)==0:
            fl=r.u(5)
            if fl==0: recs.append(('end',)); break
            rec={'flags':fl}
            if fl&1:
                n=r.u(5); rec['move']=(r.s_(n),r.s_(n))
            if fl&2: rec['fs0']=r.u(nf)
            if fl&4: rec['fs1']=r.u(nf)
            if fl&8: rec['ls']=r.u(nl)
            if fl&16: rec['new']=True; break
            recs.append(('style',rec))
        else:
            if r.u(1)==1:
                n=r.u(4)+2
                if r.u(1): recs.append(('line',r.s_(n),r.s_(n)))
                else:
                    if r.u(1): recs.append(('line',0,r.s_(n)))
                    else: recs.append(('line',r.s_(n),0))
            else:
                n=r.u(4)+2
                recs.append(('curve',r.s_(n),r.s_(n),r.s_(n),r.s_(n)))
    return nf,nl,recs
def decode_shape(s):
    r=BitR(s); nf=r.u(4); nl=r.u(4); recs=[]
    while True:
        if r.u(1)==0:
            fl=r.u(5)
            if fl==0: recs.append(('end',)); break
            rec={'flags':fl}
            if fl&1:
                n=r.u(5); rec['move']=(r.s_(n),r.s_(n))
            if fl&2: rec['fs0']=r.u(nf)
            if fl&4: rec['fs1']=r.u(nf)
            if fl&8: rec['ls']=r.u(nl)
            if fl&16: rec['new']=True; break
            recs.append(('style',rec))
        else:
            if r.u(1)==1:
                n=r.u(4)+2
                if r.u(1): recs.append(('line',r.s_(n),r.s_(n)))
                else:
                    if r.u(1): recs.append(('line',0,r.s_(n)))
                    else: recs.append(('line',r.s_(n),0))
            else:
                n=r.u(4)+2
                recs.append(('curve',r.s_(n),r.s_(n),r.s_(n),r.s_(n)))
    return nf,nl,recs
