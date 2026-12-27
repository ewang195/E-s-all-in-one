@echo off
setlocal
rem Builds ScriptLauncher.exe from the scripts in the src folder.
cd /d "%~dp0"
if not exist "src\launcher.py" cd ..
if not exist "src\launcher.py" (
    echo Put build.bat in the folder that contains "src".
    goto :fail
)

python -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))"
if errorlevel 1 (
    echo Python 3.10 or newer with Tkinter is required, and must be on PATH.
    goto :fail
)

echo Setting up a build environment...
if not exist ".buildenv\Scripts\python.exe" python -m venv .buildenv
if errorlevel 1 goto :fail
set "PY=.buildenv\Scripts\python.exe"

"%PY%" -m pip install "pyinstaller>=6" pypdf tkinterdnd2 PyPDF2 pyzipper py7zr rarfile Pillow img2pdf
if errorlevel 1 goto :fail

echo Building the exe. This can take a few minutes...
"%PY%" -m PyInstaller --noconfirm --clean --onefile ^
    --name ScriptLauncher ^
    --hide-console hide-early ^
    --paths src ^
    --hidden-import PDF ^
    --hidden-import pdf_merge ^
    --hidden-import SORT ^
    --hidden-import EXTRACT_ZIPS ^
    --hidden-import content ^
    --collect-all tkinterdnd2 ^
    --distpath . ^
    --workpath build ^
    --specpath build ^
    src\launcher.py
if errorlevel 1 goto :fail

echo.
echo Done: %CD%\ScriptLauncher.exe
pause
exit /b 0

:fail
echo.
echo Build failed. See the messages above.
pause
exit /b 1
