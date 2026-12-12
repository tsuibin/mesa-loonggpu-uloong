#!/usr/bin/env bash
set -e
ROOT=/home/username/uloong-chroot/root
mount -t proc proc "$ROOT/proc" 2>/dev/null || true
mount --bind /dev "$ROOT/dev" 2>/dev/null || true
chroot "$ROOT" /usr/bin/bash -c '
export PATH=/usr/bin:/bin
unset LD_PRELOAD
cd /work/mesa
rm -rf /work/destdir
mkdir -p /work/destdir
echo "=== DESTDIR staged install begin $(date) ==="
DESTDIR=/work/destdir /usr/bin/ninja-111 -C builddir install > /work/install.log 2>&1
rc=$?
echo "=== install exit=$rc ==="
tail -20 /work/install.log
echo "=== staged tree ==="
find /work/destdir -type f -o -type l | sort
exit $rc
'
