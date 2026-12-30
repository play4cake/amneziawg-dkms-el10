#!/usr/bin/env bash
# EN: Build the patched module against the kernel-devel of an EL10 container image.
#   Needs podman or docker; nothing is installed on the host and no root is needed with rootless podman.
#   The upstream tag and commit are read from install-el10.sh, so the test always uses the pinned source.
#
#   Usage: tests/build-in-container.sh [image]   (default docker.io/rockylinux/rockylinux:10)
#   Give full image names: podman cannot ask which registry a short name means when there is no terminal.
# RU: Собирает исправленный модуль с kernel-devel из образа контейнера EL10.
#   Нужен podman или docker; на хост ничего не ставится, с podman без root права root не нужны.
#   Тег и коммит исходников читаются из install-el10.sh, поэтому тест всегда берёт закреплённую версию.
#
#   Запуск: tests/build-in-container.sh [образ]   (по умолчанию docker.io/rockylinux/rockylinux:10)
#   Указывайте полное имя образа: без терминала podman не может спросить, какой реестр имеется в виду.
set -euo pipefail

image="${1:-docker.io/rockylinux/rockylinux:10}"
repo="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
engine="$(command -v podman || command -v docker || true)"
[ -n "$engine" ] || { echo "error: podman or docker is required" >&2; exit 1; }

tag="$(sed -n 's/^DEFAULT_TAG="\(.*\)"$/\1/p' "$repo/install-el10.sh")"
commit="$(sed -n 's/^DEFAULT_COMMIT="\(.*\)"$/\1/p' "$repo/install-el10.sh")"
[ -n "$tag" ] && [ -n "$commit" ] || { echo "error: DEFAULT_TAG/DEFAULT_COMMIT not found in install-el10.sh" >&2; exit 1; }

echo "== $image, upstream $tag ($commit)"
"$engine" run --rm --pull=missing -v "$repo:/repo:ro" "$image" \
  bash /repo/tests/container-build-inner.sh "$tag" "$commit"
