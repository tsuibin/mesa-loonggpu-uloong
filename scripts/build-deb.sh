#!/usr/bin/env bash
set -e
ROOT=/home/username/uloong-chroot/root
mount -t proc proc "$ROOT/proc" 2>/dev/null || true
mount --bind /dev "$ROOT/dev" 2>/dev/null || true
chroot "$ROOT" /usr/bin/bash -c '
export PATH=/usr/bin:/bin
unset LD_PRELOAD
cd /work
/usr/bin/python3.14 /work/make_deb.py 2>&1
'
