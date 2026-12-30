<p align="center"><img src="docs/banner.png" alt="amneziawg-dkms-el10" width="100%"></p>

<p align="center"><a href="#english">🇬🇧 English</a> · <a href="#russian">🇷🇺 Русский</a></p>

<p align="center">
  <a href="https://github.com/play4cake/amneziawg-dkms-el10/releases"><img src="https://img.shields.io/github/v/tag/play4cake/amneziawg-dkms-el10?label=release&amp;style=flat-square&amp;color=7cc4ff&amp;labelColor=231b4a" alt="Release"></a>
  <a href="https://github.com/play4cake/amneziawg-dkms-el10/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/play4cake/amneziawg-dkms-el10/ci.yml?branch=main&amp;label=CI&amp;style=flat-square&amp;labelColor=231b4a" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/play4cake/amneziawg-dkms-el10?style=flat-square&amp;color=a99be0&amp;labelColor=231b4a" alt="License: MIT"></a>
  <img src="docs/badges/el10.svg" alt="RHEL, Rocky Linux, AlmaLinux and CentOS Stream 10">
  <img src="docs/badges/kernel-module.svg" alt="AmneziaWG kernel module">
  <img src="docs/badges/dkms.svg" alt="DKMS: built again for every new kernel">
  <img src="docs/badges/python.svg" alt="Python 3.9+, standard library only">
</p>

<a id="contents"></a>

## 📖 Contents · Содержание

| 🇬🇧 English | 🇷🇺 Русский |
| --- | --- |
| [🛡️ amneziawg-dkms-el10](#english) | [🛡️ amneziawg-dkms-el10](#russian) |
| [🔍 Why the build fails](#en-why) | [🔍 Почему сборка падает](#ru-why) |
| [📦 What you need](#en-what-you-need) | [📦 Что нужно](#ru-what-you-need) |
| [🚀 Install](#en-install) | [🚀 Установка](#ru-install) |
| [🔧 Only the patch](#en-patch) | [🔧 Только патч](#ru-patch) |
| [🔄 Kernel updates](#en-updates) | [🔄 Обновление ядра](#ru-updates) |
| [🧹 Remove](#en-remove) | [🧹 Удаление](#ru-remove) |
| [🔒 Safety](#en-safety) | [🔒 Безопасность](#ru-safety) |
| [❓ Problems](#en-problems) | [❓ Если что-то не так](#ru-problems) |
| [📄 License](#en-license) | [📄 Лицензия](#ru-license) |

<a id="english"></a>

# 🛡️ amneziawg-dkms-el10

The [AmneziaWG kernel module](https://github.com/amnezia-vpn/amneziawg-linux-kernel-module) does not build on current **RHEL 10 family** kernels: RHEL, Rocky Linux, AlmaLinux and CentOS Stream 10. This repo fixes the build and installs the module with DKMS, so it is rebuilt for every new kernel on its own.

Why bother with the kernel module? Without it, `awg-quick` falls back to `amneziawg-go`, and every tunnel becomes a separate process. On one 2 GB VPN server, 29 tunnels took about 840 MB of RAM. With the kernel module the same tunnels take almost nothing.

<p align="center"><img src="docs/memory.png" alt="29 tunnels: amneziawg-go runs 29 processes and takes about 840 MB of RAM, the kernel module takes almost nothing" width="90%"></p>

<a id="en-why"></a>
## 🔍 Why the build fails

EL10 kernels say `6.12` in `LINUX_VERSION_CODE`, but every minor release pulls in more APIs from 6.15–6.18. The module's `compat.h` looks only at the version number, so it declares these APIs a second time:

| API | Mainline | RHEL 10.0 / 10.1 | RHEL 10.2 | 10.3 | CentOS Stream 10 |
| --- | --- | --- | --- | --- | --- |
| `timer_container_of` | 6.16 | – | ✓ | ✓ | ✓ |
| `netif_threaded_enable` | 6.17 | – | ✓ | ✓ | ✓ |
| `WQ_PERCPU` | 6.18 | – | ✓ | ✓ | ✓ |
| `struct sockaddr_inet` | 6.17 | – | – | ✓ | ✓ |
| `struct rtnl_newlink_params` | 6.15 | – | – | ✓ | ✓ |
| `struct chacha_state` | 6.16 | – | – | – | ✓ |

The 10.0–10.2 columns come from upstream pull request #258. The 10.3 column was checked on Rocky and Alma 10.3, and the Stream 10 column on kernel 6.12.0-295.

`WQ_PERCPU` does not even break the build. On these kernels it is an enum, so the compat `#define WQ_PERCPU 0` silently replaces the real flag.

The set changes from one minor release to the next, so a `RHEL_MAJOR == 10` switch is wrong: it fixes 10.3 and breaks 10.0. `el10-compat-patch.py` makes the build look at the kernel headers instead. Upstream already does the same for `crypto_memneq` and `addr_gen_mode`.

The first five checks give the same `compat.h` as upstream pull request [#258](https://github.com/amnezia-vpn/amneziawg-linux-kernel-module/pull/258), still open in December 2026. The `struct chacha_state` check is extra: that pull request does not cover it. Once upstream ships EL10 support in a release, you no longer need this repo.

<p align="center"><img src="docs/why-it-fails.png" alt="Before: compat.h looks at the version number and declares struct sockaddr_inet again. After: the build looks into the kernel headers. Below: six APIs by release" width="100%"></p>

<a id="en-what-you-need"></a>
## 📦 What you need

- 🖥️ RHEL, Rocky Linux, AlmaLinux or CentOS Stream 10, with root.
- 📦 `dkms` from EPEL: `dnf install epel-release`.
- 🧱 `kernel-devel` for the running kernel. The installer pulls it in; if you have just updated the kernel, reboot first.
- 🔐 With Secure Boot on, DKMS has to sign the module with a key enrolled in MOK, or the kernel refuses to load it.

<a id="en-install"></a>
## 🚀 Install

```bash
git clone https://github.com/play4cake/amneziawg-dkms-el10.git
cd amneziawg-dkms-el10
sudo ./install-el10.sh
```

The installer:

1. installs `kernel-devel`, `dkms`, `elfutils-libelf-devel`, `gcc`, `make` and `git`;
2. fetches the pinned upstream tag and stops if it does not point to the expected commit;
3. applies the patch and copies the source to `/usr/src/amneziawg-<version>`;
4. builds and installs the module for the running kernel with DKMS;
5. writes `/etc/modules-load.d/amneziawg.conf` and loads the module.

<p align="center"><img src="docs/how-it-works.png" alt="Five steps of the installer, what happens with a new kernel, what to check if a build fails, the checks of the script" width="100%"></p>

<p align="center"><img src="docs/terminal-install.svg" alt="Animated terminal: install-el10.sh, dkms status, a second run" width="95%"><br><sub>Example. A still frame: <a href="docs/terminal-install.png">terminal-install.png</a></sub></p>

Check the result:

```bash
dkms status amneziawg
lsmod | grep amneziawg
```

| Option | What it does |
| --- | --- |
| `--rebuild` | build again for the running kernel from the existing source |
| `--reinstall` | remove this version and install it from scratch |
| `--uninstall` | remove the module from DKMS, its source and the autoload file |
| `--no-autoload` | skip step 5 |
| `--force` | try on a system that is not RHEL 10 family |

To build another upstream release, give both the tag and its commit: `sudo AWG_TAG=v3.1.x AWG_COMMIT=<40-character hash> ./install-el10.sh`. Run `git ls-remote https://github.com/amnezia-vpn/amneziawg-linux-kernel-module <tag>` to see the hash.

<a id="en-patch"></a>
## 🔧 Only the patch

Check the state of a source tree without changing it:

```bash
python3 el10-compat-patch.py --check /usr/src/amneziawg-3.1.20261113
```

The exit code is 0 if the tree is patched, 1 if not yet, 2 on an error.

Apply the patch:

```bash
python3 el10-compat-patch.py path/to/amneziawg-linux-kernel-module/src
```

The script changes two files, `compat/compat.h` and `compat/Kbuild.include`:

- if any change does not apply, it writes nothing;
- each file is written atomically, and if the second write fails, the first file is restored;
- a second run changes nothing;
- a tree patched with an older `ISRHEL10` variant is refused: start from a clean source.

On a mainline kernel the patch changes nothing, because the version checks still decide first.

<a id="en-updates"></a>
## 🔄 Kernel updates

DKMS builds the module for each new kernel from the patched source in `/usr/src`. If such a build fails, `awg-quick` quietly goes back to `amneziawg-go`: the VPN keeps working, but memory use grows again. To check:

```bash
dkms status amneziawg
pidof amneziawg-go
```

- `dkms status amneziawg`: the running kernel must be listed as installed.
- `pidof amneziawg-go`: should print nothing.

<a id="en-remove"></a>
## 🧹 Remove

```bash
sudo ./install-el10.sh --uninstall
```

This removes the module from DKMS for all kernels, its source and the autoload file. A loaded module stays in memory until a reboot or `modprobe -r amneziawg`.

<a id="en-safety"></a>
## 🔒 Safety

The installer runs as root, so it is careful about what it runs:

- 📌 The upstream source is pinned. The tag must point to a known commit, and the build stops if it does not.
- 🌐 Only `https://` is accepted for the repository. There is no `curl | sh`: apart from the upstream source, the installer only fetches packages with `dnf`.
- 🧾 Tag, commit and URL are checked against strict patterns before they reach `git`, `sed` or `rm`.
- 🔒 A lock stops two runs from overlapping.
- 🏷️ An existing `/usr/src` tree is reused only if this script put it there from the same commit.
- 🧪 Upstream code that runs as root: `make dkms-install`, which copies files, and the DKMS build of the module itself.

[SECURITY.md](SECURITY.md) lists every path the installer writes and says how to report a vulnerability.

<a id="en-problems"></a>
## ❓ Problems

- 📦 **`No match for argument: dkms`.** Enable EPEL: `dnf install epel-release`.
- 🧱 **`kernel-devel-<version>` not found.** The running kernel is older than the one in the repos. Reboot into the latest kernel and run again.
- 🔐 **`Key was rejected by service` on modprobe.** Secure Boot is on, and the module is not signed with an enrolled key.
- 🛠️ **The build fails.** Read `/var/lib/dkms/amneziawg/<version>/build/make.log`. A newer kernel may have brought another backport; please open an issue with the first `error:` line.

Tested on Rocky Linux 10.3, AlmaLinux 10.3 and CentOS Stream 10. CI builds the module against all three on every change and once a week, to catch new kernels.

To run the checks yourself: `python3 -m unittest discover -s tests` for the patch and the installer's input checks, and `tests/build-in-container.sh <image>` to build the module in an EL10 container. It needs podman or docker; rootless podman is enough.

<p align="center"><img src="docs/terminal-build-test.png" alt="Terminal: in Rocky Linux 10.3, AlmaLinux 10.3 and CentOS Stream 10 containers the upstream source fails to build, the patched one builds" width="95%"><br><sub>Output of <code>tests/build-in-container.sh</code>, December 2026</sub></p>

<a id="en-license"></a>
## 📄 License

[MIT](LICENSE) for the scripts in this repo. The AmneziaWG module itself is GPL-2.0 and is not included. Not affiliated with Amnezia, Red Hat, Rocky Linux or AlmaLinux.

<p align="right"><a href="#contents">⬆️ Contents</a></p>

---

<a id="russian"></a>

# 🛡️ amneziawg-dkms-el10

[Модуль ядра AmneziaWG](https://github.com/amnezia-vpn/amneziawg-linux-kernel-module) не собирается на свежих ядрах **семейства RHEL 10**: RHEL, Rocky Linux, AlmaLinux и CentOS Stream 10. Этот репозиторий чинит сборку и ставит модуль через DKMS. Под каждое новое ядро модуль потом пересобирается сам.

Зачем модуль ядра? Без него `awg-quick` берёт `amneziawg-go`, и каждый туннель становится отдельным процессом. На VPN-сервере с 2 ГБ памяти 29 туннелей занимали около 840 МБ. С модулем ядра те же туннели почти не занимают памяти.

<p align="center"><img src="docs/memory.png" alt="29 туннелей: amneziawg-go — это 29 процессов и около 840 МБ памяти, модуль ядра почти не занимает памяти" width="90%"></p>

<a id="ru-why"></a>
## 🔍 Почему сборка падает

Ядра EL10 сообщают в `LINUX_VERSION_CODE` версию `6.12`, но с каждым минорным выпуском в них приходят новые API из 6.15–6.18. `compat.h` модуля смотрит только на номер версии и объявляет их второй раз:

| API | Mainline | RHEL 10.0 / 10.1 | RHEL 10.2 | 10.3 | CentOS Stream 10 |
| --- | --- | --- | --- | --- | --- |
| `timer_container_of` | 6.16 | – | ✓ | ✓ | ✓ |
| `netif_threaded_enable` | 6.17 | – | ✓ | ✓ | ✓ |
| `WQ_PERCPU` | 6.18 | – | ✓ | ✓ | ✓ |
| `struct sockaddr_inet` | 6.17 | – | – | ✓ | ✓ |
| `struct rtnl_newlink_params` | 6.15 | – | – | ✓ | ✓ |
| `struct chacha_state` | 6.16 | – | – | – | ✓ |

Столбцы 10.0–10.2 взяты из запроса #258 в апстриме. Столбец 10.3 проверен на Rocky и Alma 10.3, столбец Stream 10 на ядре 6.12.0-295.

`WQ_PERCPU` сборку даже не роняет. В этих ядрах это значение enum, и `#define WQ_PERCPU 0` из compat молча подменяет настоящий флаг.

Набор меняется от выпуска к выпуску, поэтому переключатель «`RHEL_MAJOR == 10`» не годится: 10.3 он чинит, а 10.0 ломает. `el10-compat-patch.py` заставляет сборку проверять заголовки ядра. Апстрим уже делает так для `crypto_memneq` и `addr_gen_mode`.

Первые пять проверок дают тот же `compat.h`, что запрос [#258](https://github.com/amnezia-vpn/amneziawg-linux-kernel-module/pull/258) в апстриме. На декабрь 2026 он не принят. Проверка `struct chacha_state` добавлена сверх него: её в том запросе нет. Когда поддержка EL10 выйдет в релизе апстрима, этот репозиторий больше не нужен.

<p align="center"><img src="docs/why-it-fails.png" alt="До: compat.h смотрит на номер версии и объявляет struct sockaddr_inet второй раз. После: сборка смотрит в заголовки ядра. Ниже: шесть функций по выпускам" width="100%"><br><sub>Схема (подписи на английском), внизу таблица API по выпускам</sub></p>

<a id="ru-what-you-need"></a>
## 📦 Что нужно

- 🖥️ RHEL, Rocky Linux, AlmaLinux или CentOS Stream 10 и root.
- 📦 `dkms` из EPEL: `dnf install epel-release`.
- 🧱 `kernel-devel` под текущее ядро. Установщик поставит его сам, но после обновления ядра сначала перезагрузитесь.
- 🔐 Если включён Secure Boot, DKMS должен подписать модуль ключом из MOK, иначе ядро его не загрузит.

<a id="ru-install"></a>
## 🚀 Установка

```bash
git clone https://github.com/play4cake/amneziawg-dkms-el10.git
cd amneziawg-dkms-el10
sudo ./install-el10.sh
```

Установщик:

1. ставит `kernel-devel`, `dkms`, `elfutils-libelf-devel`, `gcc`, `make` и `git`;
2. скачивает закреплённый тег апстрима и останавливается, если тег указывает не на ожидаемый коммит;
3. применяет патч и копирует исходники в `/usr/src/amneziawg-<версия>`;
4. собирает и ставит модуль под текущее ядро через DKMS;
5. прописывает автозагрузку в `/etc/modules-load.d/amneziawg.conf` и загружает модуль.

<p align="center"><img src="docs/how-it-works.png" alt="Пять шагов установщика, что происходит с новым ядром, что смотреть при сбое сборки, проверки скрипта" width="100%"></p>

<p align="center"><img src="docs/terminal-install.svg" alt="Анимированный терминал: install-el10.sh, dkms status, повторный запуск" width="95%"><br><sub>Пример. Статичный кадр: <a href="docs/terminal-install.png">terminal-install.png</a></sub></p>

Проверьте результат:

```bash
dkms status amneziawg
lsmod | grep amneziawg
```

| Ключ | Что делает |
| --- | --- |
| `--rebuild` | пересобрать под текущее ядро из уже лежащих исходников |
| `--reinstall` | удалить эту версию и поставить заново |
| `--uninstall` | убрать модуль из DKMS, исходники и файл автозагрузки |
| `--no-autoload` | пропустить шаг 5 |
| `--force` | попробовать на системе не из семейства RHEL 10 |

Чтобы собрать другой релиз апстрима, задайте и тег, и его коммит: `sudo AWG_TAG=v3.1.x AWG_COMMIT=<хеш из 40 символов> ./install-el10.sh`. Хеш покажет `git ls-remote https://github.com/amnezia-vpn/amneziawg-linux-kernel-module <тег>`.

<a id="ru-patch"></a>
## 🔧 Только патч

Проверить состояние исходников, ничего не меняя:

```bash
python3 el10-compat-patch.py --check /usr/src/amneziawg-3.1.20261113
```

Код возврата 0, если исходники пропатчены, 1, если ещё нет, 2 при ошибке.

Применить патч:

```bash
python3 el10-compat-patch.py path/to/amneziawg-linux-kernel-module/src
```

Меняются два файла, `compat/compat.h` и `compat/Kbuild.include`:

- если хоть одно место не найдено, скрипт ничего не пишет;
- каждый файл записывается атомарно, а если вторая запись не удалась, первый файл возвращается как был;
- повторный запуск ничего не меняет;
- дерево, пропатченное старым вариантом с `ISRHEL10`, скрипт не трогает: начните с чистых исходников.

На обычном ядре без бэкпортов патч ничего не меняет: первыми по-прежнему решают проверки версии.

<a id="ru-updates"></a>
## 🔄 Обновление ядра

DKMS сам собирает модуль под новое ядро из пропатченных исходников в `/usr/src`. Если сборка упала, `awg-quick` молча вернётся на `amneziawg-go`. VPN при этом работает, но память снова растёт. Как проверить:

```bash
dkms status amneziawg
pidof amneziawg-go
```

- `dkms status amneziawg`: в списке должно быть текущее ядро со статусом installed.
- `pidof amneziawg-go`: не должен ничего выводить.

<a id="ru-remove"></a>
## 🧹 Удаление

```bash
sudo ./install-el10.sh --uninstall
```

Команда убирает модуль из DKMS для всех ядер, исходники и файл автозагрузки. Уже загруженный модуль остаётся в памяти до перезагрузки или `modprobe -r amneziawg`.

<a id="ru-safety"></a>
## 🔒 Безопасность

Установщик работает от root, поэтому осторожен в том, что запускает:

- 📌 Исходники апстрима закреплены: тег должен указывать на известный коммит, иначе сборка останавливается.
- 🌐 Для репозитория принимается только `https://`. `curl | sh` нет: кроме исходников апстрима установщик скачивает только пакеты через `dnf`.
- 🧾 Тег, коммит и адрес проверяются строгими шаблонами до того, как попадут в `git`, `sed` или `rm`.
- 🔒 Блокировка не даёт запустить две копии одновременно.
- 🏷️ Уже лежащие исходники в `/usr/src` используются, только если их положил этот скрипт из того же коммита.
- 🧪 Код апстрима, который выполняется от root: `make dkms-install` (копирует файлы) и сборка самого модуля через DKMS.

Все пути, куда пишет установщик, перечислены в [SECURITY.md](SECURITY.md). Там же сказано, как сообщить об уязвимости.

<a id="ru-problems"></a>
## ❓ Если что-то не так

- 📦 **`No match for argument: dkms`.** Включите EPEL: `dnf install epel-release`.
- 🧱 **Нет `kernel-devel-<версия>`.** Работает ядро старее того, что в репозиториях. Перезагрузитесь в новое ядро и запустите снова.
- 🔐 **`Key was rejected by service` при modprobe.** Включён Secure Boot, а модуль не подписан ключом из MOK.
- 🛠️ **Сборка падает.** Смотрите `/var/lib/dkms/amneziawg/<версия>/build/make.log`. Возможно, новое ядро принесло ещё один бэкпорт. Создайте issue с первой строкой `error:`.

Проверено на Rocky Linux 10.3, AlmaLinux 10.3 и CentOS Stream 10. CI собирает модуль под все три при каждом изменении и раз в неделю, чтобы заметить новые ядра.

Запустить проверки самому: `python3 -m unittest discover -s tests` проверяет патч и разбор параметров установщика, а `tests/build-in-container.sh <образ>` собирает модуль в контейнере EL10. Нужен podman или docker, хватит podman без root.

<p align="center"><img src="docs/terminal-build-test.png" alt="Терминал: в контейнерах Rocky Linux 10.3, AlmaLinux 10.3 и CentOS Stream 10 исходники апстрима не собираются, с патчем собираются" width="95%"><br><sub>Вывод <code>tests/build-in-container.sh</code>, декабрь 2026</sub></p>

<a id="ru-license"></a>
## 📄 Лицензия

Скрипты репозитория под лицензией [MIT](LICENSE). Сам модуль AmneziaWG под GPL-2.0 и в репозиторий не входит. Проект не связан с Amnezia, Red Hat, Rocky Linux и AlmaLinux.

<p align="right"><a href="#contents">⬆️ Содержание</a></p>
