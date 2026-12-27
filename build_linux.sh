#!/usr/bin/env bash
# Builds ScriptLauncher for Linux from the scripts in the src folder.
fail() {
    echo "Build failed: $1"
    read -rp "Press Enter to close..."
    exit 1
}

cd "$(dirname "$0")" || fail "could not open the script's folder"
[ -f src/launcher.py ] || cd ..
[ -f src/launcher.py ] || fail "put this file in the folder that contains src"

python3 -c "import sys, tkinter, venv; sys.exit(sys.version_info < (3, 10))" ||
    fail "Python 3.10+ with Tkinter and venv is required. Try: sudo apt install python3-tk python3-venv"

echo "Setting up a build environment..."
PY=.buildenv-linux/bin/python
[ -x "$PY" ] || python3 -m venv .buildenv-linux || fail "could not create the environment"

"$PY" -m pip install "pyinstaller>=6" pypdf tkinterdnd2 PyPDF2 pyzipper py7zr \
    rarfile Pillow img2pdf || fail "could not install packages"

echo "Building. This can take a few minutes..."
"$PY" -m PyInstaller --noconfirm --clean --onefile \
    --name ScriptLauncher \
    --paths src \
    --hidden-import PDF \
    --hidden-import pdf_merge \
    --hidden-import SORT \
    --hidden-import EXTRACT_ZIPS \
    --hidden-import content \
    --collect-all tkinterdnd2 \
    --distpath dist-linux \
    --workpath build/linux \
    --specpath build/linux \
    src/launcher.py || fail "PyInstaller reported an error"

echo
echo "Done: $PWD/dist-linux/ScriptLauncher"
read -rp "Press Enter to close..."
