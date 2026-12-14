# Informicus — downloads

Installers for **Informicus**, a private, hardened Chromium browser with ad/tracker blocking, a phishing shield and an encrypted password vault with fingerprint unlock (Touch ID / Windows Hello).

Download the latest version from **[Releases](../../releases/latest)**:

| System | File |
|---|---|
| Mac with Apple chip (M1–M4) | `Informicus-<version>-arm64.pkg` |
| Mac with Intel chip | `Informicus-<version>-x64.pkg` |
| Windows (no installer) | `Informicus-<version>-win.zip` — extract to a permanent folder, run `Informicus.exe` |
| Windows (installer) | `Informicus-Setup-<version>.exe` |

There is no "portable" Windows version any more: it unpacked itself into the temporary folder at every start and ran from there, which security software rightly treats as suspicious.

Each release comes with `SHA256SUMS` files. To check a download on Windows: `Get-FileHash .\Informicus-Setup-<version>.exe` and compare with the line for that file; on macOS: `shasum -a 256 Informicus-<version>-arm64.pkg`.

Informicus checks for new versions by itself and shows a **Download** button that opens this page.

The installers are not code-signed yet: macOS may say the publisher is unknown (right-click → Open the first time), and Windows SmartScreen may show "Unknown publisher" (More info → Run anyway). Do not install on a managed work computer without your IT department's approval.

This repository contains only the installers; the source code is private.
