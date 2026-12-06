# Installation

## Windows x64

Download and extract the **Rill-AI-Windows-x64** artifact from the latest successful Windows build. It contains `Rill-AI-Setup.exe`. Run it under the Windows account that owns your existing Ollama models. Choose the desktop shortcut if wanted. Open **Start → Rill AI**. The installer is per user. The release is unsigned. Its SHA-256 checksum is supplied alongside the download.

Keep Microsoft Edge installed for the app window. The package contains the Python runtime and core libraries. Rill contacts Ollama on `127.0.0.1:11434` and starts the installed service when necessary. The desktop interface prefers port 8765 and chooses another loopback port if it is occupied.

For an existing installation of `deepseek-r1:7b`, **Model ready** completes setup. If the tag is missing, go to **Settings → Check / start Ollama**, then **Import existing GGUF** and provide the full local path. Import copies model data into Ollama storage and may need roughly 5 GB of free space. Rill never calls `ollama pull`.

## Portable edition and data

Extract every file in `Rill-AI-Portable.zip` together, then open `Rill-AI.exe`. Keep its supporting directories beside the executable. By default both editions keep the workspace in `%LOCALAPPDATA%\RillAI\Data`. A pre-existing browser-based Rill installation keeps its own browser history.

To use another drive, choose **Settings → Choose workspace folder**, enter a new local folder, then close and reopen Rill. Rill copies the database, checks it and records the new location. The original copy is retained. Speech installations keep their configured paths. An explicit `RILL_DATA_DIR` environment override takes precedence. Use **Export desktop data** for a portable copy of desktop conversations and indexed excerpts.

Uninstall through **Windows Settings → Apps → Installed apps → Rill AI**. Your workspace, Ollama installation and models remain available. Export any records you need before manually deleting the workspace.

## Rebuild from source

On 64-bit Windows, install Python 3.12, Git and Inno Setup 6. Clone the repository and check out the commit shown on the build run. From a PowerShell session in that checkout, run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m unittest discover -s tests -v
.\packaging\build.ps1
```

The build writes the executable installer, portable archive, source archive and SHA-256 list to `dist`. It also runs packaged self-tests and exercises install and uninstall in a temporary directory. The source archive step requires a Git checkout. The portable package includes the resolved Windows dependency versions. GitHub Actions runs the same build after its UI check.
