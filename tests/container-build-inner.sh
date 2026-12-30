#!/usr/bin/env bash
# EN: Runs inside an EL10 container (called by tests/build-in-container.sh): fetch the pinned upstream commit,
#   build it once as is and once patched against the container's kernel-devel. The patched build must succeed
#   without redefinition warnings; the unpatched result is only reported (older minors build either way).
# RU: Работает внутри контейнера EL10 (запускает tests/build-in-container.sh): скачивает закреплённый коммит,
#   собирает его один раз как есть и один раз с патчем, с kernel-devel контейнера. Сборка с патчем должна пройти
#   без предупреждений о переопределении; результат без патча только выводится (старые минорные версии собираются и так).
set -euo pipefail

tag="$1"
commit="$2"
url="https://github.com/amnezia-vpn/amneziawg-linux-kernel-module"

dnf -y -q install kernel-devel gcc make elfutils-libelf-devel git python3 kmod >/dev/null
kver="$(find /usr/src/kernels -mindepth 1 -maxdepth 1 -printf '%f\n' | sort -V | tail -1)"
# shellcheck disable=SC1091
. /etc/os-release
echo "== ${PRETTY_NAME:-?}, kernel-devel $kver"

work="$(mktemp -d)"
git -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" -- "$url" "$work/awg"
got="$(git -C "$work/awg" rev-parse HEAD)"
[ "$got" = "$commit" ] || { echo "error: $tag points to $got, expected $commit" >&2; exit 1; }
cp -a "$work/awg" "$work/plain"

build() {  # build <src dir> <log> · build <папка исходников> <журнал>
  make -C "$1" KERNELDIR="/usr/src/kernels/$kver" KERNELRELEASE="$kver" module >"$2" 2>&1
}

if build "$work/plain/src" "$work/plain.log"; then
  echo "unpatched upstream: builds"
else
  echo "unpatched upstream: fails: $(grep -m1 -E 'error:' "$work/plain.log" | sed 's/^.*error: //' | cut -c1-140)"
fi

python3 /repo/el10-compat-patch.py "$work/awg/src"
if ! build "$work/awg/src" "$work/patched.log"; then
  tail -40 "$work/patched.log"
  echo "error: the patched module does not build" >&2
  exit 1
fi
if grep -E 'warning: "[A-Za-z_0-9]+" redefined' "$work/patched.log"; then
  echo "error: redefinition warnings in the patched build" >&2
  exit 1
fi
echo "patched: builds, $(modinfo -F vermagic "$work/awg/src/amneziawg.ko" | cut -d' ' -f1)"
