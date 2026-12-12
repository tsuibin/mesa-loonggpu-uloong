#!/usr/bin/env bash
set -e
ROOT=/home/username/uloong-chroot/root
mount -t proc proc "$ROOT/proc" 2>/dev/null || true
mount --bind /dev "$ROOT/dev" 2>/dev/null || true
chroot "$ROOT" /usr/bin/bash -c '
export PATH=/usr/bin:/bin
unset LD_PRELOAD
cd /work/mesa
echo "=== reconfigure prefix=/usr ==="
/usr/bin/meson configure builddir --prefix=/usr 2>&1 | tail -5
echo "=== incremental rebuild begin $(date) ==="
/usr/bin/ninja-111 -C builddir -j4 > /work/rebuild.log 2>&1
rc=$?
echo "=== rebuild exit=$rc ==="
tail -15 /work/rebuild.log
[ $rc -eq 0 ] || exit $rc
echo "=== ICD json after reconfigure ==="
cat builddir/src/loonggpu/vulkan/loonggpu_icd.loongarch64.json
echo "=== DESTDIR staged install ==="
rm -rf /work/destdir && mkdir -p /work/destdir
DESTDIR=/work/destdir /usr/bin/ninja-111 -C builddir install > /work/install.log 2>&1
irc=$?
echo "=== install exit=$irc ==="
tail -12 /work/install.log
[ $irc -eq 0 ] || exit $irc
echo "=== staged files ==="
find /work/destdir -type f -o -type l | sort
'
