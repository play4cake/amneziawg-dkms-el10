"""EN: Input checks of install-el10.sh. They run before the root check, so these tests need no root and
change nothing. As root the script would go on to install packages, so the tests refuse to run as root.

Run from the repository root:  python3 -m unittest discover -s tests -v
RU: Проверки входных данных в install-el10.sh. Они выполняются до проверки на root, поэтому этим тестам root
не нужен и они ничего не меняют. От root скрипт начал бы ставить пакеты, поэтому от root тесты не запускаются.

Запуск из корня репозитория:  python3 -m unittest discover -s tests -v
"""
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "install-el10.sh")


def run(*args, **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("AWG_")}
    e.update(env)
    return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True, env=e, timeout=30)


@unittest.skipIf(os.geteuid() == 0, "must not run as root: the installer would really install")
class InstallerInputTest(unittest.TestCase):
    def test_help(self):
        r = run("--help")
        self.assertEqual(r.returncode, 0)
        for opt in ("--rebuild", "--reinstall", "--uninstall", "--no-autoload", "AWG_COMMIT"):
            self.assertIn(opt, r.stdout)

    def test_unknown_option(self):
        self.assertEqual(run("--bogus").returncode, 2)

    def test_tag_is_validated(self):
        for tag in ("v1;rm -rf /", "v3.1/../../x", "3.1.20261113", "v3.1.20261113-02 x", "v3.1&x"):
            r = run(AWG_TAG=tag, AWG_COMMIT="a" * 40)
            self.assertEqual(r.returncode, 1, tag)
            self.assertIn("AWG_TAG must look like", r.stderr)

    def test_other_tag_needs_commit(self):
        r = run(AWG_TAG="v3.1.20990101")
        self.assertEqual(r.returncode, 1)
        self.assertIn("needs AWG_COMMIT", r.stderr)

    def test_commit_is_validated(self):
        for c in ("abc", "g" * 40, "A" * 40, "a" * 39 + ";"):
            r = run(AWG_COMMIT=c)
            self.assertEqual(r.returncode, 1, c)
            self.assertIn("40-character", r.stderr)

    def test_url_is_validated(self):
        for url in ("http://github.com/x", "git://github.com/x", "https://x/ --upload-pack=touch",
                    "https://x/$(id)", "file:///etc"):
            r = run(AWG_REPO_URL=url)
            self.assertEqual(r.returncode, 1, url)
            self.assertIn("https://", r.stderr)

    def test_defaults_need_root(self):
        r = run()
        self.assertEqual(r.returncode, 1)
        self.assertIn("run as root", r.stderr)

    def test_pinned_commit_is_well_formed(self):
        with open(SCRIPT, encoding="utf-8") as f:
            text = f.read()
        line = next(ln for ln in text.splitlines() if ln.startswith("DEFAULT_COMMIT="))
        value = line.split("=", 1)[1].strip('"')
        self.assertRegex(value, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
