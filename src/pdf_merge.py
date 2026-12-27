# PDF Merger GUI
# Install:
#   pip install pypdf tkinterdnd2

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from pypdf import PdfWriter, PdfReader

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    ROOT = TkinterDnD.Tk
    DRAG = True
except ImportError:
    ROOT = tk.Tk
    DRAG = False


class App:
    def __init__(self, r):
        self.r = r
        self.r.title("PDF Merger")
        self.r.geometry("700x550")

        self.files = []
        self.drag = None
        self.merging = False

        # add / remove / clear
        t = ttk.Frame(r)
        t.pack(fill="x", padx=10, pady=10)

        ttk.Button(t, text="Add PDFs", command=self.add).pack(side="left")

        ttk.Button(t, text="Remove", command=self.remove).pack(side="left", padx=5)

        ttk.Button(t, text="Clear", command=self.clear).pack(side="left")

        # the list of files, with a scrollbar
        m = ttk.Frame(r)
        m.pack(fill="both", expand=True, padx=10)

        self.lb = tk.Listbox(m, font=("Segoe UI", 10))
        self.lb.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(m, command=self.lb.yview)
        sb.pack(side="right", fill="y")

        self.lb.config(yscrollcommand=sb.set)

        # for nudging a file up or down
        b = ttk.Frame(r)
        b.pack(fill="x", padx=10, pady=5)

        ttk.Button(b, text="Up", command=self.up).pack(side="left")

        ttk.Button(b, text="Down", command=self.down).pack(side="left", padx=5)

        ttk.Separator(r).pack(fill="x", padx=10, pady=10)

        # progress bar
        self.p = ttk.Progressbar(r, mode="determinate", length=500)
        self.p.pack(pady=5)

        # little status line under it
        self.s = ttk.Label(r, text="Ready")
        self.s.pack()

        # the main button
        self.merge_button = ttk.Button(r, text="Merge PDFs", command=self.start_merge)
        self.merge_button.pack(pady=10)

        # let people drag items around inside the list
        self.lb.bind(
            "<Button-1>", lambda e: setattr(self, "drag", self.lb.nearest(e.y))
        )

        self.lb.bind("<B1-Motion>", self.dragmove)

        self.lb.bind("<ButtonRelease-1>", lambda e: setattr(self, "drag", None))

        # dropping files in from outside (only if tkinterdnd2 is installed)
        if DRAG:
            self.lb.drop_target_register(DND_FILES)
            self.lb.dnd_bind("<<Drop>>", self.drop)

    def refresh(self):
        """Redraw the list from self.files."""
        self.lb.delete(0, tk.END)

        for f in self.files:
            self.lb.insert(tk.END, os.path.basename(f))

    def add(self):
        """Pick files with the usual open dialog, skipping repeats."""
        if self.merging:
            return

        files = filedialog.askopenfilenames(filetypes=[("PDF", "*.pdf")])

        for f in files:
            if f not in self.files:
                self.files.append(f)

        self.refresh()

    def drop(self, e):
        """Handle files dropped onto the window. Anything not a PDF is ignored."""
        if self.merging:
            return

        for f in self.r.tk.splitlist(e.data):
            if f.lower().endswith(".pdf") and f not in self.files:
                self.files.append(f)

        self.refresh()

    def remove(self):
        """Take the selected file off the list (doesn't delete it)."""
        if self.merging:
            return

        selection = self.lb.curselection()

        if selection:
            i = selection[0]
            self.files.pop(i)
            self.refresh()

    def clear(self):
        """Empty the list."""
        if self.merging:
            return

        self.files.clear()
        self.refresh()

    def up(self):
        """Swap the selected file with the one above."""
        if self.merging:
            return

        selection = self.lb.curselection()

        if selection:
            i = selection[0]

            if i > 0:
                self.files[i - 1], self.files[i] = (self.files[i], self.files[i - 1])

                self.refresh()
                self.lb.select_set(i - 1)

    def down(self):
        """Same thing, but downwards."""
        if self.merging:
            return

        selection = self.lb.curselection()

        if selection:
            i = selection[0]

            if i < len(self.files) - 1:
                self.files[i + 1], self.files[i] = (self.files[i], self.files[i + 1])

                self.refresh()
                self.lb.select_set(i + 1)

    def dragmove(self, e):
        """Swap items as the mouse moves over them."""
        if self.merging:
            return

        if self.drag is None:
            return

        n = self.lb.nearest(e.y)

        if n != self.drag and 0 <= n < len(self.files):
            self.files[self.drag], self.files[n] = (
                self.files[n],
                self.files[self.drag],
            )

            self.refresh()

            self.lb.select_set(n)
            self.lb.activate(n)

            self.drag = n

    def start_merge(self):
        """Check everything's ok, ask where to save, then kick off the merge."""
        if self.merging:
            return

        if len(self.files) < 2:
            messagebox.showerror("Error", "Select at least two PDFs.")
            return

        out = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile="merged.pdf",
        )

        if not out:
            return

        # don't let the output clobber one of the files we're reading
        output_abs = os.path.abspath(out)

        input_files = [os.path.abspath(f) for f in self.files]

        if output_abs in input_files:
            messagebox.showerror(
                "Error", "The output file cannot be one of the input PDFs."
            )
            return

        self.merging = True
        self.merge_button.config(state="disabled")

        self.s.config(text="Preparing...")

        self.p["value"] = 0

        # hand the thread its own copy of the list, to be safe
        files_to_merge = self.files.copy()

        threading.Thread(
            target=self.merge, args=(files_to_merge, out), daemon=True
        ).start()

    def update_progress(self, current, total):
        """Move the bar along. Has to run on the main thread."""
        self.p["maximum"] = total
        self.p["value"] = current

        self.s.config(text=f"Merging page {current}/{total}")

    def merge(self, files, out):
        """The actual merging. Runs off the main thread so the window doesn't freeze."""
        try:
            total = 0

            # count pages first so the bar knows how long it is
            for f in files:
                reader = PdfReader(f)
                total += len(reader.pages)

            # tkinter doesn't like other threads touching it, hence after()
            self.r.after(0, lambda: self.p.config(maximum=total, value=0))

            writer = PdfWriter()
            current = 0

            # now go through them in order
            for f in files:
                reader = PdfReader(f)

                # password-protected files aren't supported, so bail
                if reader.is_encrypted:
                    raise Exception(f"Encrypted PDF cannot be merged:\n{f}")

                for page in reader.pages:
                    writer.add_page(page)

                    current += 1

                    self.r.after(0, self.update_progress, current, total)

            # save it
            with open(out, "wb") as fp:
                writer.write(fp)

            # tell the UI we're done
            self.r.after(0, self.merge_finished, out)

        except Exception as ex:
            self.r.after(0, self.merge_error, str(ex))

    def merge_finished(self, out):
        """It worked: unlock the button and say where the file went."""
        self.merging = False

        self.merge_button.config(state="normal")

        self.s.config(text="Finished")

        messagebox.showinfo("Done", f"Merged successfully.\n\nSaved to:\n{out}")

    def merge_error(self, error):
        """Something broke: unlock the button and show why."""
        self.merging = False

        self.merge_button.config(state="normal")

        self.s.config(text="Error")

        messagebox.showerror("Error", error)


if __name__ == "__main__":
    root = ROOT()
    App(root)
    root.mainloop()