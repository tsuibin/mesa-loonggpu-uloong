#!/usr/bin/env python3
"""Resolve ULoong apt dependency closure and unpack debs into a rootfs.
No root, no maintainer scripts: parse Packages, download .deb, ar+zstd/xz+tar extract.
"""
import re,os,sys,subprocess,urllib.request,gzip,shutil
BASE='https://uloong.loongfans.cn/uloong'
HERE=os.path.dirname(os.path.abspath(__file__))
PKG=os.path.join(HERE,'Packages')
DEBS=os.path.join(HERE,'debs-all')
ROOT=os.path.join(HERE,'root')
os.makedirs(DEBS,exist_ok=True); os.makedirs(ROOT,exist_ok=True)
# parse packages
recs={}
for r in open(PKG,errors='replace').read().split('\n\n'):
    m=re.search(r'^Package: (\S+)',r,re.M)
    if not m: continue
    name=m.group(1)
    d={'name':name}
    for k in ['Version','Depends','Pre-Depends','Provides','Filename','Architecture']:
        mm=re.search(r'^'+k+r': (.+)',r,re.M)
        if mm: d[k]=mm.group(1).strip()
    recs[name]=d
provides={}
for n,d in recs.items():
    for p in d.get('Provides','').split(','):
        p=p.strip().split()[0] if p.strip() else ''
        if p: provides.setdefault(p,[]).append(n)
def parse_dep(s):
    # split on commas at top level (ignore version constraints parens and | alternatives)
    out=[]; cur=''; depth=0
    for ch in s:
        if ch=='(': depth+=1
        elif ch==')': depth-=1
        if ch==',' and depth==0:
            out.append(cur.strip()); cur=''
        else: cur+=ch
    if cur.strip(): out.append(cur.strip())
    return out
def resolve(token):
    t=token.strip()
    t=re.sub(r'\s*\(.*?\)\s*','',t)          # drop version constraint
    t=re.sub(r':\w+','',t)                    # drop arch qualifier
    t=t.strip()
    if not t: return None
    if t in recs: return t
    if t in provides: return provides[t][0]
    return None
seen=set(); queue=[]; missing=set()
def add(name):
    if name in seen: return
    seen.add(name); queue.append(name)
# top-level: what we need to build mesa + usable shell
top=sys.argv[1:] or ['bash','coreutils','dpkg','meson','ninja-build',
 'libdrm-dev','libgbm-dev','libglvnd-dev','libx11-dev','libxext-dev',
 'libwayland-dev','libxkbcommon-dev','libexpat1-dev','zlib1g-dev',
 'libdrm2','libgbm1','libglvnd0','libx11-6',
 # build-time parser/tools + deps discovered during mesa meson setup
 'bison','flex','byacc','libelf-dev','spirv-tools','spirv-tools-dev','cmake',
 'libwayland-egl-backend-dev','libwayland-egl1','libwayland-cursor0',
 'libxcb-glx0-dev','libxcb-dri2-0-dev','libxcb-dri3-dev','libxcb1-dev',
 'libxxf86vm-dev','libxcb-keysyms1-dev']
for t in top:
    r=resolve(t)
    if r: add(r)
    else: missing.add(t)
# BFS dependency closure
i=0
while i<len(queue):
    name=queue[i]; i+=1
    d=recs[name]
    for field in ['Pre-Depends','Depends']:
        for clause in parse_dep(d.get(field,'')):
            alts=[x.strip() for x in clause.split('|')]
            chosen=None
            for a in alts:
                r=resolve(a)
                if r: chosen=r; break
            if chosen: add(chosen)
            elif alts and not any(':' in a for a in alts): missing.add(clause)
print(f'closure: {len(queue)} packages, {len(missing)} unresolved',flush=True)
if missing: print('  MISSING sample:',sorted(missing)[:20],flush=True)
# download & extract
for idx,name in enumerate(queue,1):
    d=recs[name]; fn=d.get('Filename')
    if not fn: continue
    base=os.path.basename(fn); path=os.path.join(DEBS,base)
    if not os.path.exists(path):
        try:
            req=urllib.request.Request(BASE+'/'+fn,headers={'User-Agent':'uloong-rootfs'})
            data=urllib.request.urlopen(req,timeout=120).read()
            open(path,'wb').write(data)
        except Exception as e:
            print(f'  DOWNLOAD FAIL {name}: {e}',flush=True); continue
    # ar -> data.tar.* -> tar
    try:
        members=subprocess.check_output(['ar','t',path],text=True).split()
        data_m=next((m for m in members if m.startswith('data.tar')),None)
        if not data_m: continue
        raw=subprocess.check_output(['ar','p',path,data_m])
        if data_m.endswith('.zst'): dec=subprocess.run(['zstd','-dc'],input=raw,stdout=subprocess.PIPE).stdout
        elif data_m.endswith('.xz'): dec=subprocess.run(['xz','-dc'],input=raw,stdout=subprocess.PIPE).stdout
        elif data_m.endswith('.gz'): dec=gzip.decompress(raw)
        else: dec=raw
        subprocess.run(['tar','-xf','-','-C',ROOT],input=dec,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f'  EXTRACT FAIL {name}: {e}',flush=True)
    if idx%20==0: print(f'  {idx}/{len(queue)}',flush=True)
print('rootfs ready:',ROOT,flush=True)
