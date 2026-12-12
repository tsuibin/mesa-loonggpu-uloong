#!/usr/bin/env python3
"""Build standard ULoong .deb packages from the staged mesa-loonggpu install."""
import os, shutil, subprocess, hashlib

STAGE = '/work/destdir'
OUT   = '/work/uloong-debs'
VER   = '26.3.0~devel-1'
ARCH  = 'loong64'
MAINT = 'LoongGPU contributors <loonggpu@users.noreply.github.com>'

os.makedirs(OUT, exist_ok=True)

LIB = 'usr/lib/loongarch64-linux-gnu'
runtime_rel = [
    f'{LIB}/libvulkan_loonggpu.so',
    f'{LIB}/libgallium-26.3.0-devel.so',
    f'{LIB}/libEGL_mesa.so', f'{LIB}/libEGL_mesa.so.0', f'{LIB}/libEGL_mesa.so.0.0.0',
    f'{LIB}/libGLX_mesa.so', f'{LIB}/libGLX_mesa.so.0', f'{LIB}/libGLX_mesa.so.0.0.0',
    f'{LIB}/libgbm.so', f'{LIB}/libgbm.so.1', f'{LIB}/libgbm.so.1.0.0',
    f'{LIB}/dri/libdril_dri.so', f'{LIB}/dri/loonggpu_dri.so',
    f'{LIB}/gbm/dri_gbm.so',
    'usr/share/vulkan/icd.d/loonggpu_icd.loongarch64.json',
    'usr/share/glvnd/egl_vendor.d/50_mesa.json',
    'usr/share/drirc.d/00-mesa-defaults.conf',
]
dev_rel = [
    'usr/include/EGL/eglext_angle.h',
    'usr/include/EGL/eglmesaext.h',
    'usr/include/GL/internal/dri_interface.h',
    'usr/include/gbm.h',
    'usr/include/gbm_backend_abi.h',
    f'{LIB}/pkgconfig/dri.pc',
    f'{LIB}/pkgconfig/gbm.pc',
]

def copy_one(rel, dst_root):
    src = os.path.join(STAGE, rel)
    dst = os.path.join(dst_root, rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(src):
        if os.path.lexists(dst): os.remove(dst)
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copy2(src, dst)
        os.chmod(dst, 0o755 if rel.endswith('.so') or '.so.' in rel else 0o644)

def make_pkg(pkgname, section, depends, desc_long, files, workname):
    root = os.path.join(OUT, workname)
    if os.path.exists(root): shutil.rmtree(root)
    os.makedirs(os.path.join(root, 'DEBIAN'))
    for rel in files:
        copy_one(rel, root)
    ctrl = (
        f'Package: {pkgname}\n'
        f'Version: {VER}\n'
        f'Section: {section}\n'
        f'Priority: optional\n'
        f'Architecture: {ARCH}\n'
        f'Depends: {depends}\n'
        f'Maintainer: {MAINT}\n'
        f'Description: {desc_long}\n'
    )
    ctl_path = os.path.join(root, 'DEBIAN', 'control')
    open(ctl_path, 'w').write(ctrl)
    os.chmod(ctl_path, 0o644)
    deb = os.path.join(OUT, f'{pkgname}_{VER}_{ARCH}.deb')
    if os.path.exists(deb): os.remove(deb)
    r = subprocess.run(['dpkg-deb', '--build', root, deb],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f'=== dpkg-deb {pkgname} rc={r.returncode} ===')
    print(r.stdout.strip())
    if r.returncode != 0: raise SystemExit(r.returncode)
    return deb

RDEPS = ', '.join([
    'libc6', 'libstdc++6', 'libgcc-s1', 'libdrm2', 'libexpat1', 'zlib1g', 'libzstd1',
    'libudev1', 'libdisplay-info3', 'libwayland-client0',
    'libx11-6', 'libx11-xcb1', 'libxext6', 'libxxf86vm1',
    'libxcb1', 'libxcb-dri3-0', 'libxcb-glx0', 'libxcb-keysyms1',
    'libxcb-present0', 'libxcb-randr0', 'libxcb-shm0', 'libxcb-sync1',
    'libxcb-xfixes0', 'libxshmfence1',
])

debs = []
debs.append(make_pkg(
    'mesa-loonggpu', 'libs', RDEPS,
    'Mesa LoongGPU (LG200) graphics drivers',
    runtime_rel, 'pkg-runtime'))

debs.append(make_pkg(
    'mesa-loonggpu-dev', 'libdevel',
    f'mesa-loonggpu (= {VER}), libdrm-dev',
    'Mesa LoongGPU (LG200) graphics drivers - development files',
    dev_rel, 'pkg-dev'))

# manifest with raw verification evidence
lines = []
for deb in debs:
    h = hashlib.sha256(open(deb, 'rb').read()).hexdigest()
    sz = os.path.getsize(deb)
    lines.append(f'{os.path.basename(deb)}  size={sz}  sha256={h}')
    print('MANIFEST', lines[-1], flush=True)
    info = subprocess.run(['dpkg-deb', '-I', deb], capture_output=True, text=True).stdout
    print(f'=== -I {os.path.basename(deb)} ===')
    print(info.strip())
open(os.path.join(OUT, 'SHA256SUMS'), 'w').write('\n'.join(lines) + '\n')
print('=== PACKAGING DONE ===')
