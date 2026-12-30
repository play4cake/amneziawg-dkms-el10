"""EN: Tests for el10-compat-patch.py on a synthetic source tree shaped like upstream src/compat/.

Run from the repository root:  python3 -m unittest discover -s tests -v
RU: Тесты el10-compat-patch.py на искусственном дереве исходников, устроенном как src/compat/ в исходном проекте.

Запуск из корня репозитория:  python3 -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "el10-compat-patch.py")

COMPAT_H = """\
#ifdef RHEL_MAJOR
#if RHEL_MAJOR == 9
#define ISRHEL9
#endif
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0)
#define timer_container_of from_timer
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 17, 0)
#include <linux/in6.h>
struct sockaddr_inet {
\tunsigned short\tsa_family;
};
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 17, 0)
#include <linux/netdevice.h>
static inline void netif_threaded_enable(struct net_device *dev) { }
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 15, 0)
#define COMPAT_CANNOT_USE_RTNL_NEWLINK_PARAMS
struct rtnl_newlink_params {
\tstruct net *src_net;
};
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 18, 0)
#define WQ_PERCPU 0
#endif

#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0)
#include <crypto/chacha.h>
struct chacha_state {
\tu32 x[16];
};
#endif
"""

KBUILD = """\
ifeq ($(shell grep -s -F "addr_gen_mode" "$(srctree)/include/linux/ipv6.h"),)
ccflags-y += -DCOMPAT_CANNOT_USE_DEV_CNF
endif

ifdef CONFIG_HZ
ccflags-y += -DHZ_SET
endif
"""

MACROS = ("COMPAT_HAS_TIMER_CONTAINER_OF", "COMPAT_HAS_SOCKADDR_INET", "COMPAT_HAS_NETIF_THREADED_ENABLE",
          "COMPAT_HAS_RTNL_NEWLINK_PARAMS", "COMPAT_HAS_WQ_PERCPU", "COMPAT_HAS_CHACHA_STATE")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class PatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.tmp.name, "src")
        self.compat = os.path.join(self.src, "compat")
        os.makedirs(self.compat)
        self.write("compat.h", COMPAT_H)
        self.write("Kbuild.include", KBUILD)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        with open(os.path.join(self.compat, name), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.compat, name), encoding="utf-8", newline="") as f:
            return f.read()

    def test_patch_guards_every_block(self):
        r = run(self.src)
        self.assertEqual(r.returncode, 0, r.stderr)
        h = self.read("compat.h")
        for m in MACROS:
            self.assertEqual(h.count(f"&& !defined({m})"), 1, m)
        self.assertIn("#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0) && !defined(COMPAT_HAS_TIMER_CONTAINER_OF)\n"
                      "#define timer_container_of from_timer\n", h)
        self.assertIn("#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 16, 0) && !defined(COMPAT_HAS_CHACHA_STATE)\n"
                      "#include <crypto/chacha.h>\n", h)
        self.assertIn("#define ISRHEL9\n", h)  # unrelated code untouched · посторонний код не тронут

    def test_kbuild_detection_before_config_hz(self):
        run(self.src)
        k = self.read("Kbuild.include")
        for m in MACROS:
            self.assertEqual(k.count(f"ccflags-y += -D{m}\n"), 1, m)
        self.assertLess(k.index("COMPAT_HAS_CHACHA_STATE"), k.index("ifdef CONFIG_HZ"))
        self.assertGreater(k.index("COMPAT_HAS_TIMER_CONTAINER_OF"), k.index("COMPAT_CANNOT_USE_DEV_CNF"))
        self.assertIn('ifneq ($(shell grep -s -F "struct sockaddr_inet {" "$(srctree)/include/linux/in6.h"),)', k)

    def test_second_run_changes_nothing(self):
        run(self.src)
        before = (self.read("compat.h"), self.read("Kbuild.include"))
        r = run(self.src)
        self.assertEqual(r.returncode, 0)
        self.assertIn("already patched", r.stdout)
        self.assertEqual(before, (self.read("compat.h"), self.read("Kbuild.include")))

    def test_check_mode(self):
        r = run("--check", self.src)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.read("compat.h"), COMPAT_H)  # --check never writes · --check никогда не пишет
        run(self.src)
        self.assertEqual(run("--check", self.src).returncode, 0)

    def test_repo_root_and_dkms_layout(self):
        self.assertEqual(run(self.tmp.name).returncode, 0)  # repository root with src/compat · корень репозитория с src/compat
        # EN: src/ itself, like /usr/src/amneziawg-<ver>
        # RU: сама папка src/, как /usr/src/amneziawg-<ver>
        self.assertEqual(run("--check", self.src).returncode, 0)

    def test_missing_block_writes_nothing(self):
        self.write("compat.h", COMPAT_H.replace("#define WQ_PERCPU 0\n", ""))
        r = run(self.src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("WQ_PERCPU", r.stderr)
        self.assertEqual(self.read("Kbuild.include"), KBUILD)

    def test_legacy_isrhel10_tree_refused(self):
        self.write("compat.h", COMPAT_H.replace("#define ISRHEL9\n", "#define ISRHEL9\n#elif RHEL_MAJOR == 10\n#define ISRHEL10\n"))
        r = run(self.src)
        self.assertEqual(r.returncode, 2)
        self.assertIn("ISRHEL10", r.stderr)

    def test_partial_tree_refused(self):
        run(self.src)
        self.write("Kbuild.include", KBUILD)
        self.assertEqual(run(self.src).returncode, 2)

    def test_unknown_layout(self):
        r = run(os.path.join(self.tmp.name, "nowhere"))
        self.assertEqual(r.returncode, 2)

    def test_path_with_spaces_and_quotes(self):
        odd = os.path.join(self.tmp.name, "dir with space 'q' $x")
        os.rename(self.src, odd)
        self.assertEqual(run(odd).returncode, 0)
        self.assertEqual(run("--check", odd).returncode, 0)

    def test_failed_second_write_restores_first(self):
        spec = importlib.util.spec_from_file_location("patch", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        real = mod.write_atomic

        def flaky(path, text):
            if path.endswith("compat.h"):
                raise OSError("disk full")
            real(path, text)

        with mock.patch.object(mod, "write_atomic", flaky), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(mod.main(["x", self.src]), 2)
        self.assertEqual(self.read("Kbuild.include"), KBUILD)
        self.assertEqual(self.read("compat.h"), COMPAT_H)
        self.assertEqual(run("--check", self.src).returncode, 1)

    def test_mode_preserved(self):
        p = os.path.join(self.compat, "compat.h")
        os.chmod(p, 0o640)
        run(self.src)
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o640)


if __name__ == "__main__":
    unittest.main()
