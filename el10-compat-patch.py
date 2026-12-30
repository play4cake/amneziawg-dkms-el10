#!/usr/bin/env python3
"""EN: Make amneziawg-linux-kernel-module build on RHEL 10 family kernels.

RHEL / Rocky / AlmaLinux / CentOS Stream 10 kernels report 6.12 in LINUX_VERSION_CODE,
but newer minor releases carry APIs backported from 6.15-6.18. The upstream compat.h
decides by version number only, declares those APIs a second time and the build fails:

    timer_container_of, struct sockaddr_inet, netif_threaded_enable,
    struct rtnl_newlink_params, WQ_PERCPU, struct chacha_state

This script teaches the build to look at the kernel's own headers instead (in
compat/Kbuild.include, the same way upstream already detects crypto_memneq and
addr_gen_mode) and to skip each compat shim when the kernel already has the API.
Which APIs are present differs between EL10 minor releases, so a blanket
"RHEL_MAJOR == 10" switch is not enough.

The first five checks match upstream pull request #258 (still open in 2026-12);
struct chacha_state is new in CentOS Stream 10 and not covered there. Stop using
this script once upstream ships EL10 support in a release.

Usage:
    el10-compat-patch.py SRC_DIR            patch in place
    el10-compat-patch.py --check SRC_DIR    report state, change nothing

SRC_DIR is the module source: the repository root, its src/ directory or an
installed DKMS tree such as /usr/src/amneziawg-<version>.

Exit codes: 0 patched (or already patched), 1 --check: not patched yet but patchable,
2 error (unknown source layout, partially or differently patched tree).
Files are only written when every change can be applied, each one atomically; if the second
write fails, the first file is put back. On a mainline kernel the patch changes nothing:
the version checks still decide first, and a header probe can only find what is really there.
RU: Позволяет собрать amneziawg-linux-kernel-module на ядрах семейства RHEL 10.

Ядра RHEL / Rocky / AlmaLinux / CentOS Stream 10 сообщают в LINUX_VERSION_CODE версию 6.12,
но в новых минорных выпусках есть API, перенесённые из 6.15-6.18. Исходный compat.h
смотрит только на номер версии, объявляет эти API второй раз, и сборка падает:

    timer_container_of, struct sockaddr_inet, netif_threaded_enable,
    struct rtnl_newlink_params, WQ_PERCPU, struct chacha_state

Скрипт учит сборку смотреть в заголовки самого ядра (в compat/Kbuild.include, так же,
как там уже определяются crypto_memneq и addr_gen_mode) и пропускать каждую
замену из compat, если в ядре этот API уже есть.
Набор API у минорных выпусков EL10 разный, поэтому общего условия
"RHEL_MAJOR == 10" недостаточно.

Первые пять проверок совпадают с pull request #258 в исходном проекте (на 2026-12 ещё открыт);
struct chacha_state появилась в CentOS Stream 10, и там её нет. Когда поддержка EL10 войдёт
в релиз исходного проекта, этот скрипт больше не нужен.

Запуск:
    el10-compat-patch.py SRC_DIR            исправить на месте
    el10-compat-patch.py --check SRC_DIR    показать состояние, ничего не менять

SRC_DIR - исходники модуля: корень репозитория, его папка src/ или
установленное дерево DKMS, например /usr/src/amneziawg-<версия>.

Коды возврата: 0 исправлено (или уже было исправлено), 1 --check: ещё не исправлено, но можно,
2 ошибка (незнакомое устройство исходников, дерево исправлено частично или иначе).
Файлы записываются, только если применимы все изменения, каждый атомарно; если вторая
запись не удалась, первый файл возвращается. На обычном ядре патч ничего не меняет:
сначала по-прежнему решают проверки версии, а проверка заголовков находит только то, что там есть.
"""
import os
import sys
import tempfile

MARK = "el10-compat-patch.py"
LEGACY_MARK = "ISRHEL10"

# EN: (macro, header under $(srctree), fixed string that proves the API exists, compat.h block start)
# RU: (макрос, заголовок в $(srctree), точная строка, которая доказывает наличие API, начало блока в compat.h)
FEATURES = (
    ("COMPAT_HAS_TIMER_CONTAINER_OF", "include/linux/timer.h", "define timer_container_of",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0)\n#define timer_container_of from_timer\n"),
    ("COMPAT_HAS_SOCKADDR_INET", "include/linux/in6.h", "struct sockaddr_inet {",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 17, 0)\n#include <linux/in6.h>\nstruct sockaddr_inet {\n"),
    ("COMPAT_HAS_NETIF_THREADED_ENABLE", "include/linux/netdevice.h", "netif_threaded_enable",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 17, 0)\n#include <linux/netdevice.h>\n"
     "static inline void netif_threaded_enable"),
    ("COMPAT_HAS_RTNL_NEWLINK_PARAMS", "include/net/rtnetlink.h", "struct rtnl_newlink_params {",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 15, 0)\n#define COMPAT_CANNOT_USE_RTNL_NEWLINK_PARAMS\n"),
    ("COMPAT_HAS_WQ_PERCPU", "include/linux/workqueue.h", "WQ_PERCPU",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 18, 0)\n#define WQ_PERCPU 0\n"),
    # EN: the 6.16 chacha API (struct chacha_state); CentOS Stream 10 has it, RHEL 10.3 does not yet
    # RU: chacha API из 6.16 (struct chacha_state); в CentOS Stream 10 он есть, в RHEL 10.3 ещё нет
    ("COMPAT_HAS_CHACHA_STATE", "include/crypto/chacha.h", "struct chacha_state {",
     "#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0)\n#include <crypto/chacha.h>\n"),
)

# EN: The detection block goes right before this line of Kbuild.include.
# RU: Блок проверки вставляется прямо перед этой строкой в Kbuild.include.
KBUILD_ANCHOR = "\nifdef CONFIG_HZ\n"


class PatchError(Exception):
    pass


def find_compat_dir(src):
    for cand in (os.path.join(src, "compat"), os.path.join(src, "src", "compat")):
        if os.path.isfile(os.path.join(cand, "compat.h")) and os.path.isfile(os.path.join(cand, "Kbuild.include")):
            return cand
    raise PatchError(f"no compat/compat.h and compat/Kbuild.include under {src}")


def kbuild_block():
    lines = [
        f"# {MARK}: RHEL 10 family kernels report 6.12 but carry APIs from 6.15-6.18.",
        "# Detect them from the kernel headers rather than the version number,",
        "# so compat.h neither redefines nor shadows them.",
    ]
    for macro, header, probe, _ in FEATURES:
        lines += [
            f'ifneq ($(shell grep -s -F "{probe}" "$(srctree)/{header}"),)',
            f"ccflags-y += -D{macro}",
            "endif",
        ]
    return "\n".join(lines) + "\n"


def state(compat_h, kbuild):
    """EN: 'patched', 'clean' or raise PatchError for anything in between.
    RU: 'patched', 'clean' или исключение PatchError для всего промежуточного.
    """
    if LEGACY_MARK in compat_h:
        raise PatchError("compat.h was patched with the older ISRHEL10 variant; start from a clean source tree")
    has_h = [f"!defined({m})" in compat_h for m, *_ in FEATURES]
    has_k = MARK in kbuild
    if all(has_h) and has_k:
        return "patched"
    if not any(has_h) and not has_k:
        return "clean"
    raise PatchError("source tree is partially patched; start from a clean source tree")


def patched_texts(compat_h, kbuild):
    for macro, _, _, start in FEATURES:
        n = compat_h.count(start)
        if n != 1:
            raise PatchError(f"compat.h: expected the block {start.splitlines()[0]!r} "
                             f"({start.splitlines()[1]!r}) once, found {n}; unsupported module version")
        first, rest = start.split("\n", 1)
        compat_h = compat_h.replace(start, f"{first} && !defined({macro})\n{rest}")
    n = kbuild.count(KBUILD_ANCHOR)
    if n != 1:
        raise PatchError(f"Kbuild.include: expected one 'ifdef CONFIG_HZ' line, found {n}; unsupported module version")
    kbuild = kbuild.replace(KBUILD_ANCHOR, "\n" + kbuild_block() + KBUILD_ANCHOR, 1)
    return compat_h, kbuild


def write_atomic(path, text):
    mode = os.stat(path).st_mode & 0o7777
    fd, tmp = tempfile.mkstemp(prefix=".el10-", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv):
    args = argv[1:]
    check = False
    if args and args[0] == "--check":
        check, args = True, args[1:]
    if len(args) != 1 or args[0].startswith("-"):
        lang = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
        en, ru = __doc__.strip().split("\nRU: ")
        print(ru if lang.startswith("ru") else en[4:], file=sys.stderr)
        return 2
    try:
        cdir = find_compat_dir(args[0])
        hp, kp = os.path.join(cdir, "compat.h"), os.path.join(cdir, "Kbuild.include")
        with open(hp, encoding="utf-8", newline="") as f:
            compat_h = f.read()
        with open(kp, encoding="utf-8", newline="") as f:
            kbuild = f.read()
        st = state(compat_h, kbuild)
        if st == "patched":
            print(f"already patched: {cdir}")
            return 0
        new_h, new_k = patched_texts(compat_h, kbuild)  # raises before anything is written · ошибка возникает до любой записи
        if check:
            print(f"not patched yet, patchable: {cdir}")
            return 1
        write_atomic(kp, new_k)
        try:
            write_atomic(hp, new_h)
        except BaseException:
            write_atomic(kp, kbuild)  # put Kbuild.include back, so the tree is clean again · вернуть Kbuild.include, чтобы дерево снова стало чистым
            raise
        print(f"patched {len(FEATURES)} compat blocks: {cdir}")
        return 0
    except (PatchError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
