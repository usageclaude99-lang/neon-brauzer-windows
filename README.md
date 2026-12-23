# Neon Browser for Windows

A standalone Windows desktop browser built with Python, PyQt6, and Qt WebEngine.

## Download

Download and run the [latest NeonBrowser.exe release](https://github.com/usageclaude99-lang/neon-brauzer-windows/releases/download/windows-latest/NeonBrowser.exe). The executable is unsigned, so Windows may show a publisher warning.

## Included features

- Browsing history and a searchable downloads manager
- Password manager backed by Windows Credential Manager
- Resume supported HTTP/HTTPS downloads after an interruption
- Regular and private browsing, customizable start page, and Tor windows

History and download records are stored under `%APPDATA%\NeonBrowser`. Downloaded files remain in the destination folder you choose. Windows Tor routing requires a separate Tor client (`tor.exe`) available on `PATH`.

## Build

Open **Actions → Build Windows EXE** and run the workflow from `main`. It builds the standalone executable and publishes it to this repository's `windows-latest` GitHub Release. Python dependencies are listed in [`requirements-windows.txt`](./requirements-windows.txt).

The build currently targets Windows using Python 3.12. This repository is dedicated to the Windows distribution; Linux installation instructions and Linux build dependencies are maintained separately.
