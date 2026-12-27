"""Script Launcher: run the five tools from one menu.

Keep this file in the same folder as PDF.py, pdf_merge.py, SORT.py,
EXTRACT_ZIPS.py and content.py.
"""

import importlib.util
import os
import queue
import runpy
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

FROZEN = getattr(sys, "frozen", False)  # True when running as the .exe
BASE_DIR = Path(sys.executable if FROZEN else __file__).resolve().parent

# "needs" maps import name -> pip package name
TOOLS = [
    {
        "file": "pdf_merge.py",
        "title": "Merge PDFs",
        "info": "Combine several PDFs into one, in the order you choose.",
        "needs": {"pypdf": "pypdf"},
    },
    {
        "file": "SORT.py",
        "title": "Sort PDFs by page count",
        "info": "MOVES PDFs into folders by page count (you set the ranges).",
        "needs": {"PyPDF2": "PyPDF2"},
    },
    {
        "file": "PDF.py",
        "title": "Image archives to PDF",
        "info": "Turn ZIP, 7Z and RAR files of images into PDFs.",
        "needs": {
            "pyzipper": "pyzipper",
            "py7zr": "py7zr",
            "rarfile": "rarfile",
            "PIL": "Pillow",
            "img2pdf": "img2pdf",
        },
    },
    {
        "file": "EXTRACT_ZIPS.py",
        "title": "Extract archives",
        "info": "Extracts ZIP/TAR files in all subfolders, then DELETES them.",
        "needs": {},
        "confirm": (
            "This extracts every ZIP, WAR and TAR-type archive in the folder "
            "you pick, including all subfolders, and permanently DELETES each "
            "archive after extracting it.\n\nContinue?"
        ),
    },
    {
        "file": "content.py",
        "title": "Export directory contents",
        "info": "Lists all files and folders in directory_contents.txt.",
        "needs": {},
        "pick_folder": True,
    },
]


class Launcher:
    def __init__(self, root):
        self.root = root
        self.root.title("Script Launcher")
        self.root.geometry("720x620")
        self.root.minsize(600, 500)

        self.processes = {}      # file name -> Popen
        self.widgets = {}        # file name -> (run button, stop button, status)
        self.events = queue.Queue()

        self.build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self.poll)

    def build_ui(self):
        menu = ttk.Frame(self.root, padding=10)
        menu.pack(fill="x")
        menu.columnconfigure(0, weight=1)

        for row, tool in enumerate(TOOLS):
            name = tool["file"]

            text = ttk.Frame(menu)
            text.grid(row=row, column=0, sticky="w", pady=6)
            ttk.Label(text, text=tool["title"], font=("Segoe UI", 11, "bold")).pack(anchor="w")
            ttk.Label(text, text=tool["info"]).pack(anchor="w")

            status = ttk.Label(menu, text="Ready", width=10)
            status.grid(row=row, column=1, padx=8)

            run = ttk.Button(menu, text="Run", command=lambda t=tool: self.run(t))
            run.grid(row=row, column=2, padx=2)

            stop = ttk.Button(menu, text="Stop", state="disabled",
                              command=lambda n=name: self.stop(n))
            stop.grid(row=row, column=3, padx=2)

            self.widgets[name] = (run, stop, status)

        ttk.Separator(self.root).pack(fill="x", padx=10)

        header = ttk.Frame(self.root, padding=(10, 6))
        header.pack(fill="x")
        ttk.Label(header, text="Output log").pack(side="left")
        ttk.Button(header, text="Clear log", command=self.clear_log).pack(side="right")

        self.log_box = scrolledtext.ScrolledText(self.root, state="disabled", wrap="word")
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def log(self, text):
        self.log_box.config(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def clear_log(self):
        self.log_box.config(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.config(state="disabled")

    def run(self, tool):
        name = tool["file"]
        path = BASE_DIR / name

        if not FROZEN and not path.is_file():  # the .exe has them built in
            messagebox.showerror("Missing script", f"Could not find:\n{path}")
            return

        missing = [pkg for module, pkg in tool["needs"].items()
                   if importlib.util.find_spec(module) is None]
        if missing:
            command = "pip install " + " ".join(missing)
            self.log(f"[{name}] Missing packages. Run: {command}")
            messagebox.showerror("Missing packages", f"Install them first:\n\n{command}")
            return

        if "confirm" in tool and not messagebox.askyesno(
                "Please confirm", tool["confirm"], icon="warning", default="no"):
            return

        # content.py asks questions with input(), so answer them for it:
        # the folder path, then Enter for "Press Enter to exit"
        answers = None
        if tool.get("pick_folder"):
            folder = filedialog.askdirectory(title="Select folder to list")
            if not folder:
                return
            answers = folder + "\n\n"

        # UTF-8 so emoji and arrows in print() don't crash on Windows
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")

        # The .exe has no python.exe to call, so it runs itself with --run
        command = ([sys.executable, "--run", name] if FROZEN
                   else [sys.executable, str(path)])

        try:
            # A separate process per tool: each keeps its own Tk window,
            # and a crash in one doesn't affect the launcher.
            process = subprocess.Popen(
                command,
                cwd=BASE_DIR,
                env=env,
                stdin=subprocess.PIPE if answers else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as error:
            messagebox.showerror("Could not start", str(error))
            return

        if answers:
            try:
                process.stdin.write(answers)
                process.stdin.close()
            except OSError:
                pass  # the script already exited; its error shows in the log

        self.processes[name] = process
        self.set_running(name, True)
        self.log(f"[{name}] Started")

        threading.Thread(target=self.watch, args=(name, process), daemon=True).start()

    def watch(self, name, process):
        """Background thread: forward output, then report the exit code."""
        for line in process.stdout:
            self.events.put(("line", name, line.rstrip()))
        self.events.put(("exit", name, process.wait()))

    def poll(self):
        """Apply background events on the Tk main thread."""
        try:
            for _ in range(200):  # cap per cycle so the window stays responsive
                kind, name, value = self.events.get_nowait()
                if kind == "line":
                    self.log(f"[{name}] {value}")
                else:
                    process = self.processes.pop(name)
                    stopped = getattr(process, "stopped_by_user", False)
                    self.set_running(name, False)
                    if stopped:
                        result = "Stopped"
                    elif value == 0:
                        result = "Closed"
                    else:
                        result = f"Error {value}"
                    self.widgets[name][2].config(text=result)
                    self.log(f"[{name}] {result}")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)

    def set_running(self, name, running):
        run, stop, status = self.widgets[name]
        run.config(state="disabled" if running else "normal")
        stop.config(state="normal" if running else "disabled")
        status.config(text="Running" if running else "Ready")

    def stop(self, name):
        process = self.processes.get(name)
        if process and process.poll() is None:
            process.stopped_by_user = True
            process.terminate()

    def close(self):
        running = [n for n, p in self.processes.items() if p.poll() is None]
        if running:
            if not messagebox.askyesno(
                    "Quit",
                    "These tools are still open:\n\n" + "\n".join(running)
                    + "\n\nStop them and quit? Unfinished work may be left incomplete."):
                return
            for name in running:
                self.stop(name)
        self.root.destroy()


def run_tool(name):
    """Inside the .exe: run one of the bundled tools."""
    # the .exe ignores PYTHONIOENCODING, so set up the streams here
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if stream:
            stream.reconfigure(encoding="utf-8", errors="replace")
    for stream in (sys.stdout, sys.stderr):
        if stream:
            stream.reconfigure(line_buffering=True)
    runpy.run_module(Path(name).stem, run_name="__main__")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--run":
        run_tool(sys.argv[2])
        sys.exit()
    root = tk.Tk()
    Launcher(root)
    root.mainloop()
