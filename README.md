# StyleLink
A simple GUI for authorship attribution and verification using neural authorship representations.

## Installation
Pre-built standalone installers (which already include the embedding model) are available on the [Releases](https://github.com/quincyhopper/StyleLink/releases/latest) page.

### macOS
1. Download **`StyleLink-macOS.dmg`** from the [latest release](https://github.com/quincyhopper/StyleLink/releases/latest).
2. Open the `.dmg` file and drag **`StyleLink.app`** into your **`Applications`** folder.
3. Launch **StyleLink** from Applications.

Because StyleLink is not yet notarised with an Apple Developer certificate, macOS will block it on first launch with *"Apple could not verify StyleLink is free of malware"*. To resolve this:
- **Via System Settings**: Click **Done**, open **System Settings -> Privacy & Security**, scroll down and click **Open Anyway**
- **Or via Terminal**: run `xattr -dr com.apple.quarantine /Applications/StyleLink.app`

### Windows
1. Download **`StyleLink-Windows-Setup.exe`** from the [latest release](https://github.com/quincyhopper/StyleLink/releases/latest).
2. Run the installer and follow the setup wizard.

If Windows SmartScreen displays *"Windows protected your PC"*, click **More Info** and then **Run anyway**.

---

### From Source

#### Requirements
- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

#### Setup & Run
```bash
git clone https://github.com/quincyhopper/StyleLink.git
cd StyleLink
uv sync
uv run stylelink
```
