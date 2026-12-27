import os
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
from queue import Queue

from PyPDF2 import PdfReader
import tkinter as tk
from tkinter import filedialog, ttk, messagebox

DEFAULT_LIMITS = [50, 100]


#pdf 
def get_pdf_page_count(file_path):
    try:
        reader = PdfReader(file_path, strict=False)
        return len(reader.pages)
    except Exception as e:
        print(f"Failed to read: {file_path}")
        print(f"Error: {e}")
        return None


def category_names(limits):
    """[50, 100] -> ['0-50_pages', '51-100_pages', '101+_pages']"""
    names, low = [], 0
    for high in limits:
        names.append(f"{low}-{high}_pages")
        low = high + 1
    names.append(f"{low}+_pages")
    return names


def categorize(pages, limits):
    names = category_names(limits)
    for name, high in zip(names, limits):
        if pages <= high:
            return name
    return names[-1]


def free_path(path):
    """Add (1), (2)... instead of overwriting an existing file."""
    stem, ext = os.path.splitext(path)
    number = 1
    while os.path.exists(path):
        path = f"{stem} ({number}){ext}"
        number += 1
    return path


#worker
def process_file(file_path, output_dir, limits):
    pages = get_pdf_page_count(file_path)
    if pages is None:
        return False

    try:
        dest_dir = os.path.join(output_dir, categorize(pages, limits))
        os.makedirs(dest_dir, exist_ok=True)
        shutil.move(file_path, free_path(os.path.join(dest_dir, os.path.basename(file_path))))
        return True
    except Exception as e:
        print(f"Failed to move: {file_path}")
        print(f"Error: {e}")
        return False


#gui
class PDFSorterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Sorter")

        self.input_dir = tk.StringVar()
        self.output_dir = tk.StringVar()

        self.limit_vars = []  # upper page limit of each category except the last
        self.create_widgets()
        self.set_limits(DEFAULT_LIMITS)

    def create_widgets(self):
        # Input folder
        tk.Label(self.root, text="Input Folder").grid(row=0, column=0, padx=10, pady=5)
        tk.Entry(self.root, textvariable=self.input_dir, width=50).grid(row=0, column=1)
        tk.Button(self.root, text="Browse", command=self.browse_input).grid(row=0, column=2)

        # Oiutput folder
        tk.Label(self.root, text="Output Folder").grid(row=1, column=0, padx=10, pady=5)
        tk.Entry(self.root, textvariable=self.output_dir, width=50).grid(row=1, column=1)
        tk.Button(self.root, text="Browse", command=self.browse_output).grid(row=1, column=2)

        # categories
        box = tk.LabelFrame(self.root, text="Categories", padx=10, pady=5)
        box.grid(row=2, column=0, columnspan=3, padx=10, pady=5, sticky="ew")
        self.rows = tk.Frame(box)
        self.rows.pack(anchor="w")
        buttons = tk.Frame(box)
        buttons.pack(anchor="w", pady=5)
        tk.Button(buttons, text="Add category", command=self.add_category).pack(side="left")
        tk.Button(buttons, text="Reset to default",
                  command=lambda: self.set_limits(DEFAULT_LIMITS)).pack(side="left", padx=5)

        # Start button
        self.start_button = tk.Button(self.root, text="Start Sorting", command=self.start_sorting)
        self.start_button.grid(row=3, column=1, pady=10)

        # Progress bar
        self.progress = ttk.Progressbar(self.root, orient="horizontal", length=400, mode="determinate")
        self.progress.grid(row=4, column=0, columnspan=3, pady=10)

    def set_limits(self, limits):
        self.limit_vars = [tk.StringVar(value=str(n)) for n in limits]
        self.draw_categories()

    def draw_categories(self):
        for widget in self.rows.winfo_children():
            widget.destroy()

        for i, var in enumerate(self.limit_vars):
            tk.Label(self.rows, text=f"Category {i + 1}: up to").grid(row=i, column=0, sticky="w")
            tk.Entry(self.rows, textvariable=var, width=8).grid(row=i, column=1, padx=5, pady=2)
            tk.Label(self.rows, text="pages").grid(row=i, column=2)
            tk.Button(self.rows, text="Remove",
                      command=lambda n=i: self.remove_category(n)).grid(row=i, column=3, padx=10)

        last = len(self.limit_vars)
        tk.Label(self.rows, text=f"Category {last + 1}: everything above").grid(
            row=last, column=0, columnspan=3, sticky="w", pady=2)

    def add_category(self):
        try:
            highest = max((int(v.get()) for v in self.limit_vars), default=0)
        except ValueError:
            messagebox.showerror("Error", "Page limits must be whole numbers.")
            return
        self.limit_vars.append(tk.StringVar(value=str(highest + 50)))
        self.draw_categories()

    def remove_category(self, index):
        del self.limit_vars[index]
        self.draw_categories()

    def read_limits(self):
        """Return the limits, or None if they are not valid."""
        try:
            limits = [int(v.get()) for v in self.limit_vars]
        except ValueError:
            return None
        if any(n < 1 for n in limits) or limits != sorted(set(limits)):
            return None
        return limits

    def browse_input(self):
        folder = filedialog.askdirectory()
        if folder:
            self.input_dir.set(folder)

    def browse_output(self):
        folder = filedialog.askdirectory()
        if folder:
            self.output_dir.set(folder)

    def start_sorting(self):
        input_dir = self.input_dir.get()
        output_dir = self.output_dir.get()

        if not os.path.isdir(input_dir) or not os.path.isdir(output_dir):
            messagebox.showerror("Error", "Please select valid folders.")
            return

        limits = self.read_limits()
        if limits is None:
            messagebox.showerror(
                "Error", "Page limits must be whole numbers above 0, each larger than the one before.")
            return

        pdf_files = [
            os.path.join(input_dir, f)
            for f in os.listdir(input_dir)
            if f.lower().endswith(".pdf")
        ]
        if not pdf_files:
            messagebox.showinfo("Info", "No PDFs found.")
            return

        self.start_button.config(state="disabled")
        self.progress["maximum"] = len(pdf_files)
        self.progress["value"] = 0

        results = Queue()
        threading.Thread(target=self.sort_pdfs, args=(pdf_files, output_dir, limits, results),
                         daemon=True).start()
        self.poll(results, len(pdf_files), 0, 0)

    def sort_pdfs(self, pdf_files, output_dir, limits, results):
        """Runs in the background; reports each file through the queue."""
        def worker(file_path):
            ok = False
            try:
                ok = process_file(file_path, output_dir, limits)
            finally:
                results.put(ok)

        with ThreadPoolExecutor(max_workers=8) as executor:
            for file_path in pdf_files:
                executor.submit(worker, file_path)

    def poll(self, results, total, done, failed):
        """Update the window from the Tk main thread."""
        while not results.empty():
            failed += not results.get()
            done += 1
        self.progress["value"] = done

        if done < total:
            self.root.after(100, self.poll, results, total, done, failed)
            return

        self.start_button.config(state="normal")
        messagebox.showinfo("Done", f"Sorted {total - failed} PDFs. Failed: {failed}.")


if __name__ == "__main__":
    root = tk.Tk()
    app = PDFSorterApp(root)
    root.mainloop()