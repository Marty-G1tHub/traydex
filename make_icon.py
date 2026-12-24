#!/usr/bin/env python3
"""Traydex icon, paper-ink B micro-texture final 2026-12-25, green 23.6%. Requires Pillow+numpy."""
import math
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import numpy as np
S=1024
SURF=(0xF6,0xF4,0xEE); LINE=(0xD4,0xCF,0xC5); ACC=(0x24,0x3F,0x38); ACC2=(0x1B,0x32,0x2C)
def hex_hard(size=S):
    m=Image.new("L",(size,size),0); d=ImageDraw.Draw(m); ap=0.409*size; c=size/2; R=ap/math.cos(math.radians(30))
    pts=[(c+R*math.cos(math.radians(a)),c+R*math.sin(math.radians(a))) for a in (0,60,120,180,240,300)]
    d.polygon(pts,fill=255)
    return m.filter(ImageFilter.GaussianBlur(size*0.012)).point(lambda p:255 if p>128 else 0)
def seg(d,size,scale,x1,y1,x2,y2,w):
    c=size/2
    d.line([c+x1*scale*size,c+y1*scale*size,c+x2*scale*size,c+y2*scale*size],fill=255,width=max(1,int(w*2*scale*size)))
def mark(kind,scale,size=S):
    m=Image.new("L",(size,size),0); d=ImageDraw.Draw(m); c=size/2
    X=lambda u:c+u*scale*size; Y=lambda v:c+v*scale*size
    if kind=="bars":
        w=0.105; gap=0.045; total=4*w+3*gap; x0=-total/2; base=0.20
        for i in range(4):
            h=0.16+0.08*i; x=x0+i*(w+gap)
            d.rounded_rectangle([X(x),Y(base-h),X(x+w),Y(base)],radius=0.012*size*scale,fill=255)
    elif kind=="key":
        cx=-0.195; R=0.160; r=0.086; sh=0.041
        d.ellipse([X(cx-R),Y(-R),X(cx+R),Y(R)],fill=255)
        d.ellipse([X(cx-r),Y(-r),X(cx+r),Y(r)],fill=0)
        xs=cx+math.sqrt(r*r-sh*sh)
        d.rectangle([X(xs),Y(-sh),X(0.335),Y(sh)],fill=255)
        for tx in (0.150,0.255): d.rectangle([X(tx),Y(sh),X(tx+0.055),Y(sh+0.110)],fill=255)
        m=m.rotate(45,resample=Image.BICUBIC,center=(c,c)).point(lambda p:255 if p>128 else 0)
    elif kind=="eraser":
        # rotated rounded rect via polygon approx: draw on layer then rotate
        layer=Image.new("L",(size,size),0); ld=ImageDraw.Draw(layer)
        ld.rounded_rectangle([X(-0.320),Y(-0.190),X(0.320),Y(0.190)],radius=0.062*size*scale,fill=255)
        ld.rectangle([X(0.055),Y(-0.20),X(0.170),Y(0.20)],fill=0)
        m=layer.rotate(28,resample=Image.BICUBIC,center=(c,c)).point(lambda p:255 if p>128 else 0)
    elif kind=="dial":
        d.ellipse([X(-0.310),Y(-0.310),X(0.310),Y(0.310)],fill=255)
        d.ellipse([X(-0.205),Y(-0.205),X(0.205),Y(0.205)],fill=0)
        seg(d,size,scale,0,0,0.118,-0.172,0.046)
        d.ellipse([X(-0.062),Y(-0.062),X(0.062),Y(0.062)],fill=255)
        for a in (0,90,180,270):
            t=math.radians(a-90)
            seg(d,size,scale,0.140*math.cos(t),0.140*math.sin(t),0.188*math.cos(t),0.188*math.sin(t),0.016)
    elif kind=="tray":
        d.rounded_rectangle([X(-0.24),Y(-0.30),X(0.24),Y(0.18)],radius=0.05*size*scale,fill=255)
        d.ellipse([X(-0.085),Y(-0.145),X(0.085),Y(0.025)],fill=0)
        d.rounded_rectangle([X(-0.32),Y(0.24),X(0.32),Y(0.32)],radius=0.04*size*scale,fill=255)
    return m
def share(kind,scale):
    hm=hex_hard(); inter=ImageChops.multiply(hm,mark(kind,scale))
    return np.asarray(inter,dtype=float).sum()/np.asarray(hm,dtype=float).sum()
def calibrate(kind,target=0.236):
    lo,hi=0.4,1.6
    for _ in range(22):
        mid=(lo+hi)/2
        if share(kind,mid)<target: lo=mid
        else: hi=mid
    return (lo+hi)/2
def render(kind):
    scale=calibrate(kind); print(kind,round(scale,3),round(share(kind,scale)*100,2))
    hm=hex_hard(); mm=ImageChops.multiply(mark(kind,scale),hm)
    y=np.linspace(0,1,S)[:,None]; paper=np.zeros((S,S,3))
    for i in range(3): paper[:,:,i]=SURF[i]*(1.012-0.024*y)
    paper+=np.random.default_rng(7).normal(0,1.6,(S,S,1))
    img=Image.fromarray(np.clip(paper,0,255).astype('uint8')).convert('RGBA')
    sh=Image.new('RGBA',(S,S),(0,0,0,0)); sh.paste(Image.new('RGBA',(S,S),(60,55,45,90)),(0,int(S*0.006)),mm)
    sh=sh.filter(ImageFilter.GaussianBlur(S*0.006))
    img.alpha_composite(Image.composite(sh,Image.new('RGBA',(S,S),(0,0,0,0)),hm))
    grad=np.zeros((S,S,3))
    for i in range(3): grad[:,:,i]=ACC[i]+(ACC2[i]-ACC[i])*y
    img.paste(Image.fromarray(np.clip(grad,0,255).astype('uint8')).convert('RGBA'),(0,0),mm)
    shifted=Image.new('L',(S,S),0); shifted.paste(mm,(0,int(S*0.004)))
    img.paste(Image.new('RGBA',(S,S),(255,252,244,110)),(0,0),ImageChops.subtract(mm,shifted))
    border=ImageChops.subtract(hm,hm.filter(ImageFilter.MinFilter(9)))
    img.paste(Image.new('RGBA',(S,S),LINE+(255,)),(0,0),border)
    img.putalpha(hm)
    return img.resize((256,256),Image.LANCZOS)

def _largest_first(path):
    import struct
    d=pathlib.Path(path).read_bytes(); n=struct.unpack('<H',d[4:6])[0]; entries=[]
    for i in range(n):
        e=d[6+i*16:6+(i+1)*16]; size,off=struct.unpack('<II',e[8:16])
        entries.append((e[0] or 256,e,d[off:off+size]))
    entries.sort(key=lambda x:-x[0])
    out=bytearray(struct.pack('<HHH',0,1,n)); body=bytearray(); offset=6+16*n
    for _,e,data in entries:
        out+=e[:8]+struct.pack('<II',len(data),offset); body+=data; offset+=len(data)
    pathlib.Path(path).write_bytes(bytes(out)+bytes(body))

if __name__=="__main__":
    import sys,pathlib
    out=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(__file__).with_name("tray.ico")
    sizes=[256,128,64,60,48,40,36,32,30,24,20,16]
    im=render("tray"); im.save(out,sizes=[(s,s) for s in sizes]); _largest_first(out); print(f"written {out}")
