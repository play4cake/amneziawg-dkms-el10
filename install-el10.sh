#!/usr/bin/env bash
# EN: install-el10.sh - build and install the AmneziaWG kernel module with DKMS on a RHEL 10 family host
#   (RHEL, Rocky Linux, AlmaLinux, CentOS Stream 10), applying el10-compat-patch.py first.
#
#   The upstream source is fetched from a pinned tag and refused unless the tag points to the expected
#   commit. DKMS keeps the patched source in /usr/src/amneziawg-<version> and rebuilds the module for
#   every new kernel on its own; run this script again only to change the version or after a failed build.
# RU: install-el10.sh - собирает и ставит модуль ядра AmneziaWG через DKMS на системах семейства RHEL 10
#   (RHEL, Rocky Linux, AlmaLinux, CentOS Stream 10), сначала применяя el10-compat-patch.py.
#
#   Исходники берутся с закреплённого тега и отклоняются, если тег указывает не на ожидаемый
#   коммит. DKMS хранит исправленные исходники в /usr/src/amneziawg-<версия> и сам пересобирает модуль
#   для каждого нового ядра; снова запускать скрипт нужно только для смены версии или после неудачной сборки.
set -euo pipefail
umask 022

DEFAULT_TAG="v3.1.20261113-02"
DEFAULT_COMMIT="63ed35de3d3f135b17e8eae0b84949e7700303be"
AWG_REPO_URL="${AWG_REPO_URL:-https://github.com/amnezia-vpn/amneziawg-linux-kernel-module}"
AWG_TAG="${AWG_TAG:-$DEFAULT_TAG}"
AWG_COMMIT="${AWG_COMMIT:-}"
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
PATCH="$HERE/el10-compat-patch.py"
MARKER=".el10-compat-source"
LOCK="/run/amneziawg-dkms-el10.lock"
MODLOAD="/etc/modules-load.d/amneziawg.conf"
MODE=install
AUTOLOAD=1
FORCE=0

usage() {
  cat <<'EOF'
Usage: sudo ./install-el10.sh [--rebuild | --reinstall | --uninstall] [--no-autoload] [--force]

  (no option)    install, or do nothing if DKMS already has the module for the running kernel
  --rebuild      build and install again for the running kernel from the existing patched source
  --reinstall    remove this version's source and builds, then fetch, patch and install from scratch
  --uninstall    remove the DKMS module (all kernels), its source and the autoload file
                 (a loaded module stays in memory until reboot or "modprobe -r amneziawg")
  --no-autoload  do not write /etc/modules-load.d/amneziawg.conf and do not load the module now
  --force        run on a system that is not RHEL 10 family

Environment:
  AWG_TAG       upstream tag (default v3.1.20261113-02)
  AWG_COMMIT    full commit hash the tag must point to; required when AWG_TAG is changed
  AWG_REPO_URL  upstream repository, https only
EOF
}

log() { printf '==> %s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

for a in "$@"; do
  case "$a" in
    --rebuild) MODE=rebuild ;;
    --reinstall) MODE=reinstall ;;
    --uninstall) MODE=uninstall ;;
    --no-autoload) AUTOLOAD=0 ;;
    --force) FORCE=1 ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done

# --- input checks: everything below runs as root and some values reach sed, make and rm -rf · проверка входных данных: всё ниже работает от root, а часть значений попадает в sed, make и rm -rf ---
[[ "$AWG_TAG" =~ ^v[0-9]+(\.[0-9]+)+(-[0-9]+)?$ ]] || die "AWG_TAG must look like v3.1.20261113-02"
if [ -z "$AWG_COMMIT" ]; then
  [ "$AWG_TAG" = "$DEFAULT_TAG" ] \
    || die "AWG_TAG=$AWG_TAG needs AWG_COMMIT=<40-character commit hash> (git ls-remote $AWG_REPO_URL $AWG_TAG)"
  AWG_COMMIT="$DEFAULT_COMMIT"
fi
[[ "$AWG_COMMIT" =~ ^[0-9a-f]{40}$ ]] || die "AWG_COMMIT must be a full 40-character commit hash"
[[ "$AWG_REPO_URL" =~ ^https://[A-Za-z0-9./_-]+$ ]] || die "AWG_REPO_URL must be a plain https:// URL"
ver="${AWG_TAG#v}"
ver="${ver%%-*}"                       # v3.1.20261113-02 -> 3.1.20261113 · из v3.1.20261113-02 получается 3.1.20261113
src_dir="/usr/src/amneziawg-$ver"
kernel="$(uname -r)"

[ "$(id -u)" -eq 0 ] || die "run as root"
[ -f "$PATCH" ] || die "missing $PATCH (keep it next to install-el10.sh)"
command -v python3 >/dev/null || die "python3 is required"
command -v flock >/dev/null || die "flock (util-linux) is required"
exec 9>"$LOCK"
flock -n 9 || die "another install-el10.sh is running"

dkms_has() {  # dkms_has [kernel] - is this version installed (for that kernel)? · dkms_has [ядро] - установлена ли эта версия (для этого ядра)?
  local out
  out="$(dkms status -m amneziawg -v "$ver" ${1:+-k "$1"} 2>/dev/null || true)"
  [[ "$out" == *installed* ]]
}
dkms_known() {
  local out
  out="$(dkms status -m amneziawg -v "$ver" 2>/dev/null || true)"
  [ -n "$out" ]
}
remove_version() {
  if command -v dkms >/dev/null && dkms_known; then
    log "removing amneziawg/$ver from DKMS (all kernels)"
    dkms remove -m amneziawg -v "$ver" --all >/dev/null
  fi
  if [ -d "$src_dir" ]; then
    log "removing $src_dir"
    rm -rf -- "$src_dir"
  fi
}

if [ "$MODE" = uninstall ]; then
  remove_version
  rm -f -- "$MODLOAD"
  log "done; the module stays loaded until reboot or 'modprobe -r amneziawg'"
  exit 0
fi

[ -r /etc/os-release ] || die "/etc/os-release not found"
# shellcheck disable=SC1091
. /etc/os-release
case " ${ID:-} ${ID_LIKE:-} " in
  *" rhel "*|*" centos "*) el=1 ;;
  *) el=0 ;;
esac
if [ "$el" -ne 1 ] || [ "${VERSION_ID%%.*}" != "10" ]; then
  [ "$FORCE" -eq 1 ] || die "expected a RHEL 10 family system, found ${PRETTY_NAME:-unknown} (use --force to try anyway)"
  warn "${PRETTY_NAME:-unknown} is not RHEL 10 family, continuing because of --force"
fi
if command -v mokutil >/dev/null && [[ "$(mokutil --sb-state 2>/dev/null || true)" == *enabled* ]]; then
  warn "Secure Boot is on: the module must be signed with a key enrolled in MOK, or modprobe will refuse it"
fi

if [ "$MODE" = install ] && dkms_has "$kernel"; then
  log "amneziawg $ver is already installed for $kernel (--rebuild or --reinstall to build again)"
else
  [ "$MODE" = reinstall ] && remove_version

  log "installing build dependencies"
  dnf install -y -q "kernel-devel-$kernel" dkms elfutils-libelf-devel gcc make git \
    || die "dnf failed; dkms comes from EPEL (dnf install epel-release), kernel-devel must match $kernel"

  if [ -d "$src_dir" ]; then
    # EN: Source from an earlier run: reuse it only if this script put it there from the same commit.
    # RU: Исходники от прошлого запуска: используем, только если их положил этот скрипт из того же коммита.
    [ "$(cat "$src_dir/$MARKER" 2>/dev/null || true)" = "$AWG_TAG $AWG_COMMIT" ] \
      || die "$src_dir was not installed by this script from $AWG_TAG; use --reinstall to replace it"
    python3 "$PATCH" --check "$src_dir" >/dev/null || die "$src_dir is not patched; use --reinstall"
    log "reusing $src_dir"
  else
    tmp="$(mktemp -d)"
    trap 'rm -rf -- "$tmp"' EXIT
    log "fetching $AWG_TAG"
    git -c advice.detachedHead=false clone -q --depth 1 --branch "$AWG_TAG" -- "$AWG_REPO_URL" "$tmp/awg"
    got="$(git -C "$tmp/awg" rev-parse HEAD)"
    [ "$got" = "$AWG_COMMIT" ] || die "tag $AWG_TAG points to $got, expected $AWG_COMMIT; refusing to build"
    # EN: The tag carries version 1.0.0 in dkms.conf and the Makefile; use the release version instead,
    #   so /usr/src/amneziawg-<version>, "dkms -v" and "modinfo amneziawg" agree.
    # RU: В dkms.conf и Makefile этого тега стоит версия 1.0.0; вместо неё ставим версию релиза,
    #   чтобы /usr/src/amneziawg-<версия>, "dkms -v" и "modinfo amneziawg" совпадали.
    sed -i "s/^PACKAGE_VERSION=.*/PACKAGE_VERSION=\"$ver\"/" "$tmp/awg/src/dkms.conf"
    sed -i "s/^WIREGUARD_VERSION = .*/WIREGUARD_VERSION = $ver/" "$tmp/awg/src/Makefile"
    python3 "$PATCH" "$tmp/awg/src"
    make -C "$tmp/awg/src" dkms-install >/dev/null
    printf '%s %s\n' "$AWG_TAG" "$AWG_COMMIT" > "$src_dir/$MARKER"
    python3 "$PATCH" --check "$src_dir" >/dev/null || die "$src_dir is not patched after dkms-install"
  fi

  dkms_known || dkms add -m amneziawg -v "$ver" >/dev/null
  force=()
  [ "$MODE" = install ] || force=(--force)
  log "building amneziawg $ver for $kernel (a few minutes)"
  dkms build -m amneziawg -v "$ver" -k "$kernel" "${force[@]}" >/dev/null \
    || die "build failed, see /var/lib/dkms/amneziawg/$ver/build/make.log"
  dkms install -m amneziawg -v "$ver" -k "$kernel" "${force[@]}" >/dev/null
  dkms_has "$kernel" || die "DKMS does not list amneziawg $ver as installed for $kernel"
  log "installed amneziawg $ver for $kernel"
fi

if [ "$AUTOLOAD" -eq 1 ]; then
  printf '# AmneziaWG kernel module (DKMS, installed by install-el10.sh)\namneziawg\n' > "$MODLOAD"
  modprobe amneziawg || die "modprobe amneziawg failed (see dmesg)"
  log "module loaded: amneziawg $(modinfo -F version amneziawg 2>/dev/null || echo '?')"
fi
