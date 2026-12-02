# tex2docx: LaTeX to Word converter

Turns a LaTeX document written with `thesis-library.cls` (like `Phase1.tex` and
`Phase2.tex`) into a Word `.docx` with the same cover page, chapter title pages,
numbered figures and tables, code listings and a table of contents.

## What's in this folder

| File | What it does |
|---|---|
| `tex2docx.sh` | The script you run. It does every step below for you. |
| `prepare.py` | Simplifies the LaTeX so pandoc can read it, and reads the cover page details. |
| `build.js` | Writes the Word file. |
| `README.md` | This guide. |

Keep the three code files together in one folder. You never run `prepare.py` or `build.js` yourself.

---

## 1. Install the tools (once)

You need five programs: **pdflatex**, **pdftoppm**, **pandoc**, **Node.js** (with npm) and **python3**.

### macOS

```bash
brew install --cask mactex-no-gui     # pdflatex
brew install poppler pandoc node      # pdftoppm, pandoc, node + npm
```

python3 already comes with macOS. If you don't have Homebrew, get it from https://brew.sh.
After installing MacTeX, open a new terminal so `pdflatex` is on your PATH.

### Linux (Ubuntu / Debian)

```bash
sudo apt install texlive-latex-extra texlive-pictures texlive-fonts-recommended \
                 poppler-utils pandoc nodejs npm python3
```

### Windows

The script is a bash script, so use **WSL** (Windows Subsystem for Linux):

1. In PowerShell as administrator, run `wsl --install`, then restart.
2. Open the **Ubuntu** app and run the Linux command above.
3. Your Windows files are under `/mnt/c/...` inside WSL, e.g.
   `cd /mnt/c/Users/<you>/Documents/MASM-Enterprise-Managment-System`.

### Check everything is installed

```bash
pdflatex --version && pdftoppm -v && pandoc --version && node --version && python3 --version
```

Each line should print a version. pandoc should be **3.1 or newer**.

The LaTeX packages the documents use are listed in the project's main README. With
TinyTeX or a minimal TeX Live, install them with `tlmgr install ...` as shown there.

---

## 2. Put the tool in the repository

Copy this `tex2docx` folder into the repo as `tools/tex2docx/`, so you have:

```
MASM-Enterprise-Managment-System/
├── docs/
│   ├── Phase1/Phase1.tex
│   └── Phase2/Phase2.tex
└── tools/
    └── tex2docx/
        ├── tex2docx.sh
        ├── prepare.py
        ├── build.js
        └── README.md
```

On macOS or Linux, make the script runnable once:

```bash
chmod +x tools/tex2docx/tex2docx.sh
```

---

## 3. Convert a document

From the repository root:

```bash
tools/tex2docx/tex2docx.sh docs/Phase2/Phase2.tex docs/Phase2/Phase2_Group102.docx
```

- The first argument is the `.tex` file.
- The second argument is where to save the `.docx`. Leave it out to save next to the
  `.tex` with the same name (e.g. `docs/Phase2/Phase2.docx`).

The first run takes a little longer because it installs the `docx` npm package into
`~/.cache/tex2docx`. After that it takes about 30 seconds.

A successful run prints something like:

```
Compiling Phase2.tex ...
prepared 15 figures
/…/docs/Phase2/Phase2_Group102.docx: 3 chapters, 15 figures, 9 tables
```

Check that the chapter, figure and table counts match the PDF.

---

## 4. Open it in Word and update the fields

The table of contents and the lists of tables and figures are Word fields, filled in by Word itself:

1. Open the `.docx` in Word.
2. When Word asks **"This document contains fields that may refer to other files. Update the fields?"**, click **Yes**.
3. If it doesn't ask: press **Ctrl+A** (Cmd+A on Mac), then **F9**, then save.

On a Mac with Microsoft Word installed, the script does this automatically at the end.

Then check the cover page, skim each figure and save.

---

## Writing LaTeX that converts cleanly

The tool reads your document as it is, but follows a few rules:

- **Cover page:** comes from these commands in the `.tex`: `\thesisTitle` (text after
  `\\` becomes the subtitle), `\byLabel`, `\studentName`, `\supervisorLabel`,
  `\supervisorName`, `\degreeLineALabel`, `\universityName`, `\deanshipName`,
  `\regionName`, `\degreemonthName`, `\degreeyearName`. The logo comes from
  `\universitylogo` in the `.cls` file.
- **Body:** everything from the first `\printchaptertitle{...}` (or `\chapter{...}`)
  to `\end{document}`. The cover, contents and list pages before it are rebuilt by the tool.
- **Every figure needs a caption.** Put `\caption{...}` or `\captionof{figure}{...}`
  right after `\includegraphics`. A figure without one stops the build with an error
  that names it.
- **Table widths** come from `p{...}` columns (`p{0.3\linewidth}` or `p{5cm}`). `l`,
  `c` and `r` columns share whatever width is left. Tables with 5 or more columns use
  a smaller font.
- **Cross-references** (`\ref{...}`) are replaced with the numbers from the PDF.
- **Code** in `lstlisting` or `verbatim` becomes a shaded Courier block.
- **Simple maths** such as `$i \times 37$` becomes plain text (×, ≤, →). Complex
  equations are not supported.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `Missing tool: pandoc` (or another) | Install it (step 1), then open a new terminal. |
| `pdflatex failed` | The `.tex` has a LaTeX error. The script prints the first errors; fix them so the PDF builds. |
| `figures without a caption: ...` | Add a `\caption{...}` after each figure it lists. |
| A section or chapter is missing in Word | Upgrade pandoc to 3.1 or newer. If it still happens, look at the table just before the missing part and simplify its column spec. |
| `Permission denied` when running the script | Run `chmod +x tools/tex2docx/tex2docx.sh`, or run it as `bash tools/tex2docx/tex2docx.sh ...`. |
| Table of contents is empty | Update fields in Word (step 4). |
| `npm` errors on the first run | Check your internet connection, or set `TEX2DOCX_CACHE` to a folder you can write to. |
| Figures look blurry | They're rendered at 200 dpi. Change `-r 200` in `prepare.py` to `-r 300`. |
