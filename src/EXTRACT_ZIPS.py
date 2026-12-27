import os
import zipfile
import tarfile
import tkinter as tk
from tkinter import filedialog

ZIP_TYPES = {".zip", ".war"}
TAR_TYPES = {".tar", ".gz", ".tgz", ".bz2", ".xz"}

def extract_zip(path, target_dir):
    with zipfile.ZipFile(path, 'r') as z:
        z.extractall(target_dir)

def extract_tar(path, target_dir):
    with tarfile.open(path, 'r:*') as t:
        t.extractall(target_dir)

def extract_archive(file_path):
    base_dir = os.path.dirname(file_path)
    name = os.path.splitext(os.path.basename(file_path))[0]
    extract_path = os.path.join(base_dir, name)

    # prevent overwriting existing extracted folder
    if os.path.exists(extract_path):
        print(f"[SKIP] Already exists: {extract_path}")
        return

    os.makedirs(extract_path, exist_ok=True)

    ext = os.path.splitext(file_path)[1].lower()

    try:
        if ext in ZIP_TYPES:
            print(f"[ZIP] {file_path} → {extract_path}")
            extract_zip(file_path, extract_path)

        elif ext in TAR_TYPES or file_path.endswith(".tar.gz") or file_path.endswith(".tgz"):
            print(f"[TAR] {file_path} → {extract_path}")
            extract_tar(file_path, extract_path)

        else:
            return

        # delete only after successful extraction
        os.remove(file_path)
        print(f"[DELETE] {file_path}")

    except Exception as e:
        print(f"[ERROR] {file_path} → {e}")

def scan_folder(root):
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            extract_archive(os.path.join(dirpath, f))

if __name__ == "__main__":
    # popup folder picker
    root = tk.Tk()
    root.withdraw()

    folder = filedialog.askdirectory(title="Select folder to scan")

    if folder:
        print(f"[START] Scanning: {folder}")
        scan_folder(folder)
        print("[DONE]")
    else:
        print("[CANCELLED]")