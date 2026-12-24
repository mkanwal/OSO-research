#!/bin/sh
# box.sh WORK RO CPU_S MEM_MB NPROC OUT_MB UID GROUP cmd...   Runs cmd with WORK as its only writable folder.
# Must be started as root inside new namespaces: see box.py. RO is a read-only folder shown at /ro, or "-".
# GROUP is the memory cgroup to run in: --as counts one process's address space, not memory held through files.
set -eu
W=$1 RO=$2 CPU=$3 MEM=$4 NPROC=$5 OUT=$6 ID=$7 GROUP=$8; shift 8
echo 0 > "$GROUP/cgroup.procs"
mount --make-rprivate /
R=/mnt
mount -t tmpfs -o size=16m,mode=755 none $R
mkdir $R/usr $R/w $R/proc $R/dev $R/ro $R/old
for d in bin lib lib64 sbin; do
  if [ -L /$d ]; then ln -s "$(readlink /$d)" $R/$d
  elif [ -d /$d ]; then mkdir $R/$d; mount --bind /$d $R/$d; mount -o remount,bind,ro $R/$d; fi
done
mount --bind /usr $R/usr; mount -o remount,bind,ro $R/usr
if [ "$RO" != - ]; then mount --bind "$RO" $R/ro; mount -o remount,bind,ro $R/ro; fi
mount --bind "$W" $R/w; mount -o remount,bind,nosuid,nodev $R/w
mount -t proc -o nosuid,nodev,noexec proc $R/proc
for d in null urandom; do touch $R/dev/$d; mount --bind /dev/$d $R/dev/$d; done
cd $R; pivot_root . old; umount -l /old; rmdir /old
mount -o remount,ro /
cd /w
exec prlimit --cpu="$CPU" --as=$((MEM*1024*1024)) --nproc="$NPROC" --fsize=$((OUT*1024*1024)) --core=0 -- \
  setpriv --reuid="$ID" --regid="$ID" --clear-groups --bounding-set=-all --inh-caps=-all --ambient-caps=-all --no-new-privs \
  env -i PATH=/ro/bin:/usr/local/bin:/usr/bin:/bin HOME=/w TMPDIR=/w LANG=C.UTF-8 LEAN_PATH=/w "$@"
