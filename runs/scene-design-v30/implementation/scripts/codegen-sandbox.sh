set -eu
SANDBOX_ROOT="$1"
PROGRAM_INPUT="$2"
PROGRAM_OUTPUT="$3"
PYTHON_RUNTIME="$4"
CJK_FONT="$5"
mount --make-rprivate /
mount -t tmpfs -o size=96m,nosuid,nodev tmpfs "$SANDBOX_ROOT"
mkdir -p "$SANDBOX_ROOT"/usr "$SANDBOX_ROOT"/lib "$SANDBOX_ROOT"/lib64 "$SANDBOX_ROOT"/bin "$SANDBOX_ROOT"/opt/venv "$SANDBOX_ROOT"/input "$SANDBOX_ROOT"/output "$SANDBOX_ROOT"/tmp "$SANDBOX_ROOT"/dev "$SANDBOX_ROOT"/etc/fonts "$SANDBOX_ROOT"/fonts "$SANDBOX_ROOT"/proc
for SYSTEM_PATH in /usr /lib /lib64 /bin /etc/fonts; do
    mount --bind "$SYSTEM_PATH" "$SANDBOX_ROOT$SYSTEM_PATH"
    mount -o remount,bind,ro "$SANDBOX_ROOT$SYSTEM_PATH"
done
mount --bind "$PYTHON_RUNTIME" "$SANDBOX_ROOT/opt/venv"
mount -o remount,bind,ro "$SANDBOX_ROOT/opt/venv"
mount --bind "$PROGRAM_INPUT" "$SANDBOX_ROOT/input"
mount -o remount,bind,ro "$SANDBOX_ROOT/input"
mount --bind "$PROGRAM_OUTPUT" "$SANDBOX_ROOT/output"
touch "$SANDBOX_ROOT/fonts/NotoSansCJKsc-Regular.otf"
mount --bind "$CJK_FONT" "$SANDBOX_ROOT/fonts/NotoSansCJKsc-Regular.otf"
mount -o remount,bind,ro "$SANDBOX_ROOT/fonts/NotoSansCJKsc-Regular.otf"
for DEVICE in null zero urandom random; do
    touch "$SANDBOX_ROOT/dev/$DEVICE"
    mount --bind "/dev/$DEVICE" "$SANDBOX_ROOT/dev/$DEVICE"
done
mount -t tmpfs -o size=256m,nosuid,nodev tmpfs "$SANDBOX_ROOT/tmp"
mount -t proc -o nosuid,nodev,noexec proc "$SANDBOX_ROOT/proc"
exec chroot "$SANDBOX_ROOT" /usr/bin/setpriv --no-new-privs --bounding-set=-all /opt/venv/bin/python -I /input/program.py
