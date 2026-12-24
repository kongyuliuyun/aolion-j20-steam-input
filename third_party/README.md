# Third-party notices

The MIT license in the repository root applies to original project code. Third-party software retains its own terms. The Windows distribution packages runtime components for convenience.

| Component | Upstream and license information |
| --- | --- |
| CPython | [Python 3.10.9](https://github.com/python/cpython/tree/v3.10.9) · [PSF notices](Python-LICENSE.txt) |
| PySide6 / Shiboken / Qt | [Qt for Python 6.5.3](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.5.3-src/) and [Qt 6.5.3 sources](https://download.qt.io/archive/qt/6.5/6.5.3/) · [LGPL v3](LGPL-3.0.txt) and [GPL v3 text](GPL-3.0.txt) |
| ViGEmClient | [Native library](https://github.com/nefarius/ViGEmClient) · [MIT](ViGEmClient-LICENSE.txt). Extracted from [Nefarius.ViGEm.Client 1.21.256](https://www.nuget.org/packages/Nefarius.ViGEm.Client/1.21.256). The kernel driver is not bundled. |
| HIDAPI | [HIDAPI](https://github.com/libusb/hidapi) · [BSD](HIDAPI-LICENSE.txt) · [Cython bindings](hidapi-licenses/LICENSE.txt) |
| Bleak and PyWinRT | [Bleak](Bleak-LICENSE.txt) · [WinRT](WinRT-LICENSE.txt) |
| Python dependencies | [typing_extensions](typing-extensions-LICENSE.txt) · [async-timeout](async-timeout-LICENSE.txt) |
| PyInstaller | [Bootloader license and distribution exception](https://pyinstaller.org/en/stable/license.html) |

Qt libraries are dynamically loaded. To replace or debug those libraries, use the [build instructions](../docs/BUILD.md) with compatible versions in the Python environment and rebuild the bundle. Nothing in this project restricts modification or reverse engineering for debugging modifications to LGPL components. See [Qt license information](https://doc.qt.io/qt-6/licensing.html).
