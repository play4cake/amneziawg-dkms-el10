# Security policy

## What this project touches

`install-el10.sh` runs as root. It works like this:

- It fetches the AmneziaWG module source over `https://` from one pinned tag. If the tag does not point
  to the commit written in the script, it stops before building anything. A different tag needs its
  full commit hash as well. Tag, commit and URL are checked against strict patterns first.
- It also installs packages with `dnf`: `kernel-devel`, `dkms`, `gcc`, `make`, `git` and
  `elfutils-libelf-devel`. There is no `curl | sh`.
- It runs upstream code as root in two places: `make dkms-install`, which copies the source to
  `/usr/src`, and the module build through DKMS. Read the upstream code at the pinned commit if you
  need to trust it.
- It writes only these paths:
  - `/usr/src/amneziawg-<version>`;
  - the DKMS tree under `/var/lib/dkms`;
  - `/lib/modules/<kernel>`, through DKMS;
  - `/etc/modules-load.d/amneziawg.conf`;
  - a lock file in `/run`;
  - a temporary folder that is deleted on exit.
- It removes only its own module version, that version's source folder and the autoload file.

`el10-compat-patch.py` edits two files of the module source, `compat/compat.h` and
`compat/Kbuild.include`. It has no network access and needs no root.

## Reporting a vulnerability

Please use GitHub's private reporting: **Security → Report a vulnerability** on this repository.
Do not open a public issue for security problems. You can expect a first answer within a week.

## Supported versions

Only the latest release.
