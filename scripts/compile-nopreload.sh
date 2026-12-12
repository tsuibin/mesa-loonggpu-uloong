#!/usr/bin/env bash
set -e
ROOT=/home/username/uloong-chroot/root
mount -t proc proc "$ROOT/proc" 2>/dev/null || true
mount --bind /dev "$ROOT/dev" 2>/dev/null || true
chroot "$ROOT" /usr/bin/bash -c '
export PATH=/usr/bin:/bin
unset LD_PRELOAD
cd /work/mesa
echo "=== ninja build WITHOUT LD_PRELOAD begin $(date) ==="
/usr/bin/ninja-111 -C builddir -j4 > /work/build-nopreload.log 2>&1
rc=$?
echo "=== ninja exit=$rc $(date) ==="
tail -45 /work/build-nopreload.log
exit $rc
'
