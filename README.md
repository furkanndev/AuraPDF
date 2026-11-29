<p align="center">
  <img src="assets/app_icon_128.png" alt="AuraPDF logo" width="96" height="96" />
</p>

<h1 align="center">AuraPDF Pro</h1>

<p align="center">
  A fast, private PDF workspace for Windows and macOS.<br>
  Read, edit, sign, organize and convert documents on your own machine.
</p>

<p align="center">
  <a href="https://github.com/furkanndev/AuraPDF/releases/latest"><img src="https://img.shields.io/badge/release-Pro%20v2.3.3-2563eb?style=flat-square" alt="Latest release" /></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011%20%7C%20macOS%2014.4%2B-0078D6?style=flat-square" alt="Windows 10 and 11, macOS 14.4 or later" />
  <img src="https://img.shields.io/badge/python-3.12%2B-3776AB?style=flat-square" alt="Python 3.12 or later" />
  <img src="https://img.shields.io/badge/UI-PyQt6-41CD52?style=flat-square" alt="PyQt6" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-64748b?style=flat-square" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="https://github.com/furkanndev/AuraPDF/releases/latest"><strong>Download</strong></a>
  &nbsp;·&nbsp;
  <a href="#features">Features</a>
  &nbsp;·&nbsp;
  <a href="#development">Development</a>
  &nbsp;·&nbsp;
  <a href="#keyboard-shortcuts">Shortcuts</a>
</p>

<p align="center">
  <img src="docs/screenshots/01_reader.png" alt="AuraPDF document reader with the floating tool palette and All Tools panel" width="100%" />
</p>

## Overview

AuraPDF Pro is a desktop PDF application built with Python, PyQt6 and PyMuPDF. It brings everyday reading and advanced document work into one tabbed workspace, available in Turkish and English.

| | |
| :--- | :--- |
| **Read** | Tabs, table of contents, search, reading modes and read-aloud |
| **Edit** | In-page text editing, annotations, drawing, images, tables and media |
| **Organize** | Merge, split, reorder, rotate, extract and insert pages |
| **Convert** | Word, Excel, PowerPoint, EPUB, HTML, RTF, text, EPS and images |
| **Secure** | Passwords, permanent redaction, signatures and stamps |

## Features

### Reading workspace

- Work across multiple documents with tabs, and reopen closed tabs with `Ctrl+Shift+T`.
- Compare two documents side by side in split view.
- Navigate with the table of contents, thumbnails, bookmarks and view history.
- Switch between day, dark and sepia reading modes.
- Keep frequent tools close with the floating tool palette.

### Home and templates

Start from blank, lined, grid, Cornell or dot grid templates, and return to recent and favorite documents.

<p align="center">
  <img src="docs/screenshots/02_home.png" alt="Home screen with document templates and recommended tools" width="100%" />
</p>

### Page organization

Manage a whole document from a thumbnail grid: reorder pages by dragging, rotate, delete, duplicate, extract or insert them.

<p align="center">
  <img src="docs/screenshots/03_organize_pages.png" alt="Organize Pages workspace with a thumbnail grid" width="100%" />
</p>

### Conversion and toolbox

- Export to `.docx`, `.xlsx`, `.pptx`, `.epub`, `.html`, `.rtf`, `.txt`, `.eps`, PNG and JPG.
- Merge and split PDFs, and compress them with presets.
- Run OCR to add a searchable text layer to scanned documents.

<p align="center">
  <img src="docs/screenshots/04_export_tools.png" alt="Export panel listing the supported output formats" width="100%" />
</p>

### Editing and annotation

- Edit existing PDF text directly on the page.
- Highlight, underline, strike out, comment and add sticky notes.
- Draw with pens, highlighters and shapes.
- Add text boxes, images, GIFs, tables, audio and video.
- Add headers, footers, watermarks, backgrounds, links and Bates numbering.
- Permanently redact sensitive content.

<p align="center">
  <img src="docs/screenshots/05_edit_tools.png" alt="Edit panel with page and content tools" width="100%" />
</p>

### Forms and signatures

Fill and create AcroForms, draw or type a signature, and place images, stamps and company seals.

### Interface styles

Choose the interface that suits your work. Each style has its own layout, typography, colors and motion, and animations can be turned off in Settings.

| Grafit | Atölye | Şerit |
| :---: | :---: | :---: |
| <img src="docs/screenshots/07_style_grafit.png" alt="Grafit interface style" /> | <img src="docs/screenshots/08_style_atolye.png" alt="Atölye interface style" /> | <img src="docs/screenshots/09_style_serit.png" alt="Şerit interface style" /> |

The default Classic style offers Gray, Emerald, Purple, Crimson, Nord, Vice City and Apple themes, along with custom colors.

### Icon sets

Icons are drawn as vectors, so they stay sharp on scaled displays. Choose from six sets, each in color and monochrome, or switch to Classic Drawn.

<p align="center">
  <img src="docs/screenshots/06_icon_sets.png" alt="Icon set gallery in Settings" width="72%" />
</p>

## Installation

Download the latest release from the [Releases](https://github.com/furkanndev/AuraPDF/releases/latest) page.

### Windows

Run the `.exe` installer.

**Requirements:** 64-bit Windows 10 or 11, with 250 MB of free disk space. 4 GB of RAM is recommended.

> The installer is not code-signed yet, so Windows SmartScreen may show a warning.

### macOS

Open the `.dmg` file and drag **AuraPDF** onto the **Applications** folder.

**Requirements:** a Mac with Apple silicon (M1 or later) and macOS 14.4 or later, with 600 MB of free disk space.

The app is not notarized by Apple yet, so macOS blocks it the first time you open it:

1. Open AuraPDF from the Applications folder and click **Done** on the warning.
2. Open **System Settings > Privacy & Security**, scroll down and click **Open Anyway** next to AuraPDF.
3. Enter your password and click **Open**. You only need to do this once.

On macOS, shortcuts use the Command key instead of Ctrl (for example `⌘O` instead of `Ctrl+O`). To use the drag-and-drop action wheel, drag a PDF in Finder or on the desktop while holding `⌥⌘` (Option + Command).

## Keyboard shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Open a document |
| `Ctrl+S` / `Ctrl+Shift+S` | Save / Save as |
| `Ctrl+W` / `Ctrl+Shift+T` | Close tab / Reopen closed tab |
| `Ctrl+F` | Search in the document |
| `Ctrl+K` | Open the command palette |
| `Ctrl+D` | Document properties |
| `Ctrl++` / `Ctrl+-` | Zoom in / Zoom out |
| `Ctrl+0` / `Ctrl+2` | Fit page / Fit width |
| `Alt+Left` / `Alt+Right` | Previous / Next view |
| `F11` | Full screen |
| `F1` | Help and shortcuts |

On macOS, use `⌘` (Command) wherever the table says `Ctrl`, and `⌥` (Option) for `Alt`. Shortcuts can be changed in Settings.

## Development

### Run from source

Requires Python 3.12 or later.

Windows:

```powershell
git clone https://github.com/furkanndev/AuraPDF.git
cd AuraPDF
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

macOS:

```bash
git clone https://github.com/furkanndev/AuraPDF.git
cd AuraPDF
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

High-quality local text-to-speech is optional: `pip install -r requirements-tts.txt`

### Run the tests

```powershell
python -m unittest tests.test_static_guards tests.test_icon_sets
```

### Build the installer

`build_setup.py` builds the installer for the platform it runs on.

**Windows:** install [Inno Setup 6](https://jrsoftware.org/isinfo.php), then run:

```powershell
python build_setup.py
```

The installer is written to `Kurulum/Pro/`. Use `python build_setup.py --iss-only` to rebuild only the installer from an existing application build.

**macOS:** with Xcode Command Line Tools installed, run:

```bash
.venv/bin/python build_setup.py
```

This builds `dist/AuraPDF.app` for Apple silicon, signs it ad hoc and writes `Kurulum/Pro/AuraPDF_Pro v<version>.dmg`. To sign with a Developer ID instead, set `AURAPDF_MAC_SIGN_IDENTITY` to the signing identity before building.

### Project structure

```text
AuraPDF/
├── assets/              Application icons and shell integration files
├── docs/screenshots/    README images
├── src/
│   ├── core/            Localization, updates, speech and shell integration
│   ├── document/        Tab documents, rendering and media items
│   └── ui/              Windows, dialogs, panels, icons and interface styles
├── tests/               Regression and static guard tests
├── tools/               Windows thumbnail provider
├── build_setup.py       Application and installer build script
├── installer.iss        Inno Setup script
└── main.py              Application entry point
```

### Branches

| Branch | Edition |
| :--- | :--- |
| `aurapdf_pro_windows` | Pro edition, with the full toolset |
| `aurapdf-basic-windows` | Basic edition, with core reading, annotation and page tools |
| `aurapdf_pro_macos` | Pro edition with macOS support, built from the same code as `aurapdf_pro_windows` |

Project rules, including theming, localization and commit conventions, are in [AGENTS.md](AGENTS.md).

## License

Released under the [MIT License](LICENSE). Third-party components are listed in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
