# E-s-all-in-one

**A desktop-style hub for everyday file automation tasks.**

E-s-all-in-one packages a set of (my) frequently used scripts into a single application, so each tool can each be individually run from one UI interface.

## Files

Keep these in the same folder, with these exact names:

| File | What it does |
|---|---|
| `launcher.py` | The central menu |
| `pdf_merge.py` | Merges PDFs in the order you choose |
| `SORT.py` | Sorts PDFs into folders by page count |
| `PDF.py` | Converts archives of images into PDFs |
| `EXTRACT_ZIPS.py` | Extracts archives, then deletes them |
| `content.py` | Lists a folder’s contents, including sub dirs, in a text file |


## Getting Started

You need [Git](https://git-scm.com/downloads) installed.

```
git clone https://github.com/<username>/<repository>.git
cd <repository>
```

## Setup

You need Python 3.10 or newer, with Tkinter.

```
pip install pypdf tkinterdnd2 PyPDF2 pyzipper py7zr rarfile Pillow img2pdf
```

- RAR files also need an UnRAR tool installed on your computer.
- `tkinterdnd2` is optional. It adds drag and drop of files into the merger.

## Run

```
python launcher.py
```

Click **Run** next to a tool. **Stop** force-closes it, which can leave unfinished work behind.


### Merge PDFs
Add at least two PDFs, arrange them with **Up**, **Down** or by dragging, then click **Merge PDFs**. Encrypted PDFs are not supported.

### Sort PDFs by page count
Choose an input and an output folder. Set the page ranges with **Add category**, **Remove** and **Reset to default** (the default folders are `0-50_pages`, `51-100_pages` and `101+_pages`). PDFs are **moved** (not copied). A file whose name already exists gets a number added. Ranges are not saved between runs. Subfolders are not scanned.

### Image archives to PDF
Choose a folder of ZIP, 7Z or RAR files and an output folder, set the **Compression** slider, then click **Start**. Each archive becomes one PDF, with images resized (longest side 1284 px at most) and saved as JPEG. Compression runs from 0 (quality 95) to 100 (quality 5); the default, 39, is quality 60. Existing PDFs are skipped, and failed archives are listed in `failed.txt`.

When it shows "Done!", click **Close**.

### Extract archives
Choose a folder. ZIP, WAR and TAR-type files in it **and all its subfolders** are extracted into a folder beside each archive.

**Warning:** each archive is permanently deleted after it extracts successfully. Test on a copy first, and only extract archives you trust.

If the destination folder already exists, the archive is skipped. A failed extraction can leave a partial folder behind; remove it before trying again.

### Export directory contents
Choose a folder. The names of all files and folders in it, including subfolders, are saved to `directory_contents.txt` inside that folder.

## Author

ewang195
