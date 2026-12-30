# Changelog

## Unreleased

- README: diagrams, terminals and one row of badges; no code changes.
- README: the English and Russian parts have the same content, no comments inside code blocks.

## 1.0.0 - 2026-12-19

- `el10-compat-patch.py`: build-time detection of six APIs that RHEL 10 family kernels backport:
  `timer_container_of`, `struct sockaddr_inet`, `netif_threaded_enable`, `struct rtnl_newlink_params`,
  `WQ_PERCPU` and `struct chacha_state`.
  - The first five give the same `compat.h` as upstream pull request #258.
  - `struct chacha_state` is new in CentOS Stream 10, and that pull request does not cover it.
  - Idempotent, with a `--check` mode. Writes nothing unless every change applies.
  - Each file is written atomically, and `Kbuild.include` is restored if the second write fails.
  - Refuses trees patched with the older `ISRHEL10` variant, or patched only in part.
- `install-el10.sh`: DKMS install of a pinned upstream tag (default `v3.1.20261113-02`), with the patch applied.
  - The tag must point to the expected commit, or the install stops.
  - Tag, commit and repository URL are checked before use; only `https://` URLs are accepted.
  - A lock stops two runs from overlapping.
  - An existing `/usr/src` tree is reused only if it came from the same commit.
  - Options: `--rebuild`, `--reinstall`, `--uninstall`, `--no-autoload`, `--force`. It warns when Secure Boot is on.
- Tests:
  - unit tests for the patch and the installer's input checks;
  - `tests/build-in-container.sh`, which builds the module in Rocky, Alma and CentOS Stream 10 containers;
  - CI with ShellCheck and a secrets audit, run on every change and weekly.
- `SECURITY.md`: what the installer downloads, runs and writes as root; how to report a vulnerability.
