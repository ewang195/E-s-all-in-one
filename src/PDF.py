import sys
sys.stdout.reconfigure(encoding="utf-8")

import io
import time
import queue
import threading
import tempfile
from pathlib import Path, PurePosixPath

import tkinter as tk
from tkinter import filedialog, messagebox, ttk, scrolledtext

import pyzipper
import py7zr
import rarfile

from PIL import Image
import img2pdf

#cfg

IMAGE_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tiff",
    ".gif",
)

ARCHIVE_EXTENSIONS = (
    ".zip",
    ".7z",
    ".rar",
)

DEFAULT_COMPRESSION = 39  # 0 = best quality, 100 = smallest files (39 = quality 60)
JPEG_QUALITY = 60         # set from the slider when you press Start
MAX_DIMENSION = 1284
DPI = 100

def quality_for(compression: int) -> int:
    """Map compression 0-100 to JPEG quality 95-5."""
    return 95 - round(compression * 0.9)




def is_image(path: str) -> bool:
    return PurePosixPath(path).suffix.lower() in IMAGE_EXTENSIONS


def is_grayscale(im: Image.Image, sample_size: int = 1000, threshold: int = 10) -> bool:
    rgb = im.convert("RGB")
    pixels = list(rgb.getdata())

    step = max(1, len(pixels) // sample_size)

    for r, g, b in pixels[::step]:
        if max(abs(r - g), abs(r - b), abs(g - b)) > threshold:
            return False

    return True


def natural_sort_key(s: str):
    import re

    return [
        int(c) if c.isdigit() else c.lower()
        for c in re.split(r"(\d+)", s)
    ]


def get_leaf_paths(all_paths: list[str]) -> list[str]:
    image_paths = [p for p in all_paths if is_image(p)]

    return sorted(
        image_paths,
        key=lambda p: [
            natural_sort_key(part)
            for part in PurePosixPath(p).parts
        ],
    )


def process_image_file(
    src_path: Path,
    index: int,
    temp_dir: Path,
) -> str | None:

    unique_stem = f"{index:05d}__{src_path.stem}"

    try:
        im = Image.open(src_path)

        if is_grayscale(im):
            im = im.convert("L")
            subsampling = 0
        else:
            im = im.convert("RGB")
            subsampling = 2

        if max(im.width, im.height) > MAX_DIMENSION:
            scale = MAX_DIMENSION / max(im.width, im.height)

            im = im.resize(
                (
                    int(im.width * scale),
                    int(im.height * scale),
                ),
                Image.LANCZOS,
            )

        out_path = temp_dir / f"{unique_stem}.jpg"

        im.save(
            out_path,
            "JPEG",
            quality=JPEG_QUALITY,
            optimize=True,
            progressive=True,
            subsampling=subsampling,
        )

        return str(out_path)

    except Exception as e:
        print(f"  Warning: failed to process {src_path.name} ({e})")
        return None


def process_image_bytes(
    data: bytes,
    src_name: str,
    index: int,
    temp_dir: Path,
) -> str | None:

    unique_stem = f"{index:05d}__{PurePosixPath(src_name).stem}"

    try:
        im = Image.open(io.BytesIO(data))

        if is_grayscale(im):
            im = im.convert("L")
            subsampling = 0
        else:
            im = im.convert("RGB")
            subsampling = 2

        if max(im.width, im.height) > MAX_DIMENSION:
            scale = MAX_DIMENSION / max(im.width, im.height)

            im = im.resize(
                (
                    int(im.width * scale),
                    int(im.height * scale),
                ),
                Image.LANCZOS,
            )

        out_path = temp_dir / f"{unique_stem}.jpg"

        im.save(
            out_path,
            "JPEG",
            quality=JPEG_QUALITY,
            optimize=True,
            progressive=True,
            subsampling=subsampling,
        )

        return str(out_path)

    except Exception as e:
        print(f"  Warning: failed to process {src_name} ({e})")
        return None


#archieve readers

def read_zip(archive_path: Path, temp_dir: str, progress_cb=None) -> list[str]:
    temp = Path(temp_dir)

    with pyzipper.AESZipFile(archive_path, "r") as zf:

        all_names = [
            info.filename
            for info in zf.infolist()
            if not info.is_dir()
        ]

        ordered = get_leaf_paths(all_names)
        total = len(ordered)

        result = []

        for i, name in enumerate(ordered):
            try:
                data = zf.read(name)

                converted = process_image_bytes(
                    data,
                    name,
                    i,
                    temp,
                )

                if converted:
                    result.append(converted)

            except Exception as e:
                print(f"  Warning: failed reading {name} ({e})")

            if progress_cb:
                progress_cb(i + 1, total)

    return result


def read_7z(archive_path: Path, temp_dir: str, progress_cb=None) -> list[str]:
    temp = Path(temp_dir)

    extract_dir = temp / "extracted"
    extract_dir.mkdir(exist_ok=True)

    with py7zr.SevenZipFile(archive_path, mode="r") as zf:
        all_names = zf.getnames()

        ordered = get_leaf_paths(all_names)

        if not ordered:
            return []

        zf.extractall(path=extract_dir)

    total = len(ordered)
    result = []

    for i, name in enumerate(ordered):
        extracted_path = extract_dir / name

        if not extracted_path.exists():
            if progress_cb:
                progress_cb(i + 1, total)
            continue

        converted = process_image_file(
            extracted_path,
            i,
            temp,
        )

        if converted:
            result.append(converted)

        if progress_cb:
            progress_cb(i + 1, total)

    return result


def read_rar(archive_path: Path, temp_dir: str, progress_cb=None) -> list[str]:
    temp = Path(temp_dir)

    with rarfile.RarFile(archive_path, "r") as rf:

        all_names = [
            f.filename
            for f in rf.infolist()
            if not f.is_dir()
        ]

        ordered = get_leaf_paths(all_names)
        total = len(ordered)

        result = []

        for i, name in enumerate(ordered):
            try:
                data = rf.read(name)

                converted = process_image_bytes(
                    data,
                    name,
                    i,
                    temp,
                )

                if converted:
                    result.append(converted)

            except Exception as e:
                print(f"  Warning: failed reading {name} ({e})")

            if progress_cb:
                progress_cb(i + 1, total)

    return result


#progression UI

class ProgressUI:
    """Small Tk window with two real progress bars and a log,
    replacing the old tqdm console bars."""

    def __init__(self, root, total_archives):
        self.root = root
        self.q = queue.Queue()
        self.start_time = time.time()

        self.win = tk.Toplevel(root)
        self.win.title("Converting archives to PDF...")
        self.win.geometry("520x360")
        self.win.protocol("WM_DELETE_WINDOW", lambda: None)  # ignore close while running

        pad = {"padx": 10, "pady": 6}

        self.total_archives = max(total_archives, 1)

        self.lbl_overall = tk.Label(self.win, text=f"Overall: 0 / {total_archives} archives", anchor="w")
        self.lbl_overall.pack(fill="x", **pad)

        frm_overall = tk.Frame(self.win)
        frm_overall.pack(fill="x", padx=10)
        self.pb_overall = ttk.Progressbar(frm_overall, mode="determinate", maximum=self.total_archives)
        self.pb_overall.pack(side="left", fill="x", expand=True)
        self.lbl_overall_pct = tk.Label(frm_overall, text="0%", width=5, anchor="e")
        self.lbl_overall_pct.pack(side="left", padx=(6, 0))

        self.lbl_eta = tk.Label(self.win, text="Estimated time remaining: calculating...", anchor="w")
        self.lbl_eta.pack(fill="x", padx=10, pady=(0, 6))

        self.lbl_current = tk.Label(self.win, text="Current archive: -", anchor="w")
        self.lbl_current.pack(fill="x", **pad)

        frm_current = tk.Frame(self.win)
        frm_current.pack(fill="x", padx=10)
        self.pb_current = ttk.Progressbar(frm_current, mode="determinate", maximum=100)
        self.pb_current.pack(side="left", fill="x", expand=True)
        self.lbl_current_pct = tk.Label(frm_current, text="0%", width=5, anchor="e")
        self.lbl_current_pct.pack(side="left", padx=(6, 0))

        self.txt_log = scrolledtext.ScrolledText(self.win, height=12, state="disabled", wrap="word")
        self.txt_log.pack(fill="both", expand=True, padx=10, pady=10)

        self.root.after(100, self._poll_queue)

    # thread-safe senders (called from the worker thread) hopefully it works
    def archive_start(self, index, total, name):
        self.q.put(("archive_start", index, total, name))

    def image_progress(self, done, total):
        self.q.put(("image_progress", done, total))

    def archive_done(self, index, total):
        self.q.put(("archive_done", index, total))

    def log(self, text):
        self.q.put(("log", text))

    def finished(self):
        self.q.put(("finished", None))

    @staticmethod
    def _format_seconds(seconds: float) -> str:
        seconds = max(0, int(seconds))
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"

    def _poll_queue(self):
        try:
            while True:
                item = self.q.get_nowait()
                kind = item[0]

                if kind == "archive_start":
                    _, index, total, name = item
                    self.lbl_current.config(text=f"Current archive: {name}")
                    self.pb_current["value"] = 0
                    self.lbl_current_pct.config(text="0%")

                elif kind == "image_progress":
                    _, done, total = item
                    total = max(total, 1)
                    self.pb_current["maximum"] = total
                    self.pb_current["value"] = done
                    self.lbl_current_pct.config(text=f"{int(done / total * 100)}%")

                elif kind == "archive_done":
                    _, index, total = item
                    self.pb_overall["value"] = index
                    self.lbl_overall.config(text=f"Overall: {index} / {total} archives")
                    self.lbl_overall_pct.config(text=f"{int(index / self.total_archives * 100)}%")

                    elapsed = time.time() - self.start_time
                    remaining = total - index
                    if index > 0 and remaining > 0:
                        avg_per_archive = elapsed / index
                        eta_seconds = avg_per_archive * remaining
                        self.lbl_eta.config(
                            text=f"Estimated time remaining: {self._format_seconds(eta_seconds)}"
                        )
                    elif remaining == 0:
                        self.lbl_eta.config(text="Estimated time remaining: done")

                elif kind == "log":
                    _, text = item
                    self.txt_log.config(state="normal")
                    self.txt_log.insert("end", text + "\n")
                    self.txt_log.see("end")
                    self.txt_log.config(state="disabled")

                elif kind == "finished":
                    self.win.title("Done!")
                    self.win.protocol("WM_DELETE_WINDOW", self.root.destroy)
                    ttk.Button(self.win, text="Close", command=self.root.destroy).pack(
                        before=self.txt_log, pady=(8, 0))

        except queue.Empty:
            pass

        self.root.after(100, self._poll_queue)


#main

def convert_folder(root, input_folder: Path, output_folder: Path) -> bool:
    """Start converting. Returns False if there is nothing to do."""

    archives = sorted(
        [
            f
            for f in input_folder.iterdir()
            if f.is_file()
            and f.suffix.lower() in ARCHIVE_EXTENSIONS
        ],
        key=lambda x: natural_sort_key(x.name),
    )

    if not archives:
        messagebox.showinfo("Info", "No archives found.")
        return False

#skip existing PDFs

    to_process = []
    skipped = 0

    for archive in archives:

        pdf_path = output_folder / f"{archive.stem}.pdf"

        if pdf_path.exists():
            print(f"⏭️ Skipping existing PDF: {archive.name}")
            skipped += 1
        else:
            to_process.append(archive)

    if skipped:
        print(f"\nSkipped {skipped} existing PDFs.")

    if not to_process:
        messagebox.showinfo("Info", "Everything already converted.")
        return False


    ui = ProgressUI(root, len(to_process))
    failed = []

    def worker():
        for idx, archive in enumerate(to_process):

            ui.archive_start(idx + 1, len(to_process), archive.name)

            pdf_path = output_folder / f"{archive.stem}.pdf"

            def progress_cb(done, total):
                ui.image_progress(done, total)

            try:
                with tempfile.TemporaryDirectory() as temp_dir:

                    suffix = archive.suffix.lower()

                    if suffix == ".zip":
                        images = read_zip(archive, temp_dir, progress_cb)

                    elif suffix == ".7z":
                        images = read_7z(archive, temp_dir, progress_cb)

                    elif suffix == ".rar":
                        images = read_rar(archive, temp_dir, progress_cb)

                    else:
                        continue

                    if not images:
                        msg = f"WARNING: No images found in {archive.name}"
                        print(msg)
                        ui.log(msg)
                        ui.archive_done(idx + 1, len(to_process))
                        continue

                    with open(pdf_path, "wb") as f:
                        f.write(
                            img2pdf.convert(
                                images,
                                dpi=DPI,
                            )
                        )

                    msg = f"PDF created: {pdf_path.name}"
                    print(msg)
                    ui.log(msg)

            except Exception as e:
                msg = f"ERROR: Failed: {archive.name} ({e})"
                print(msg)
                ui.log(msg)
                failed.append(archive.name)

            ui.archive_done(idx + 1, len(to_process))
        
        #failure log

        if failed:

            failed_log = output_folder / "failed.txt"

            failed_log.write_text(
                "\n".join(failed),
                encoding="utf-8",
            )

            msg = f"WARNING: {len(failed)} archive(s) failed."
            print(msg)
            ui.log(msg)

        print("SUCCESS: All done!")
        ui.log("SUCCESS: All done!")
        ui.finished()

    root.withdraw()
    threading.Thread(target=worker, daemon=True).start()
    return True


def main():
    root = tk.Tk()
    root.title("Archives to PDF")
    root.resizable(False, False)

    frame = ttk.Frame(root, padding=12)
    frame.pack()

    input_var = tk.StringVar()
    output_var = tk.StringVar()

    for row, (label, var) in enumerate((("Archive folder", input_var),
                                        ("Output folder", output_var))):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(frame, textvariable=var, width=50).grid(row=row, column=1, padx=8)
        ttk.Button(
            frame, text="Browse",
            command=lambda v=var: v.set(filedialog.askdirectory() or v.get()),
        ).grid(row=row, column=2)

    compression = tk.IntVar(value=DEFAULT_COMPRESSION)
    description = tk.StringVar()

    def update_label(*_):
        value = compression.get()
        description.set(f"{value}  (JPEG quality {quality_for(value)})")

    ttk.Label(frame, text="Compression").grid(row=2, column=0, sticky="w", pady=(12, 0))
    tk.Scale(
        frame, from_=0, to=100, orient="horizontal", showvalue=False,
        variable=compression, command=update_label,
    ).grid(row=2, column=1, sticky="ew", padx=8, pady=(12, 0))
    ttk.Label(frame, textvariable=description).grid(row=3, column=1)
    ttk.Label(frame, text="Left: better quality. Right: smaller files.").grid(row=4, column=1)
    def reset_compression():
        compression.set(DEFAULT_COMPRESSION)
        update_label()

    ttk.Button(frame, text="Reset to default", command=reset_compression).grid(
        row=2, column=2, pady=(12, 0))
    update_label()

    def start():
        global JPEG_QUALITY
        source, target = input_var.get().strip(), output_var.get().strip()

        if not source or not target or not Path(source).is_dir() or not Path(target).is_dir():
            messagebox.showerror("Error", "Please select valid folders.")
            return

        JPEG_QUALITY = quality_for(compression.get())
        print(f"Compression {compression.get()} (JPEG quality {JPEG_QUALITY})")
        convert_folder(root, Path(source), Path(target))

    ttk.Button(frame, text="Start", command=start).grid(row=5, column=1, pady=10)
    root.mainloop()


if __name__ == "__main__":
    main()