"""Make tidy PDF versions of the CS1PX notebooks, saved next to each notebook.

Run from anywhere:
    python tools/make_pdfs.py            # all notebooks
    python tools/make_pdfs.py cycle_3    # only notebooks whose path contains "cycle_3"

Lecture notebooks are run first (in a temporary folder), so their outputs and plots are fresh;
labs are printed without outputs. Needs Jupyter (nbconvert) and Google Chrome. Takes a few minutes.

To add a notebook, or change a title, edit NOTEBOOKS below.
"""
import json, os, re, subprocess, sys, shutil, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
SUBTITLE = "CS1PX &nbsp;·&nbsp; 2026–27"

NOTEBOOKS = [
    # (path in repo, title for the PDF, run it first?)
    ("cycle_1_refresher/cycle_1_lecture_2027_code_completed.ipynb", "Cycle 1: back into Python, and from files to data structures", True),
    ("cycle_1_refresher/lab_exercises_cycle_1_2027.ipynb", "Cycle 1 lab: Python data structures, and data from files", False),
    ("cycle_2_recursion_and_searching/cycle_2_searching_and_recursion.ipynb", "Cycle 2: searching and recursion", True),
    ("cycle_2_recursion_and_searching/cycle_2_searching_recursion_lab_exercises.ipynb", "Cycle 2 lab: searching and recursion", False),
    ("cycle_3_complexity/cycle_3_lecture_notes_complexity.ipynb", "Cycle 3: running time and complexity", True),
    ("cycle_3_complexity/cycle_3_lab_exercises_complexity.ipynb", "Cycle 3 lab: time complexity and big-O notation", False),
    ("cycle_4_sorting/cycle_4_lecture_notes_sorting.ipynb", "Cycle 4: sorting", True),
    ("cycle_4_sorting/cycle_4_lab_skeleton.ipynb", "Cycle 4 lab: sorting", False),
]

PRINT_CSS = """
<style>
@page { size: A4; margin: 16mm 16mm 18mm 16mm; }
html, body { background: white !important; }
body { padding: 0 !important; margin: 0 !important; font-size: 11pt; }
.doc-title { font-family: Georgia, 'Times New Roman', serif; font-size: 22pt; font-weight: normal;
             margin: 0 0 2pt 0; padding: 0; border: none; }
.doc-sub { color: #666; margin: 0 0 14pt 0; padding-bottom: 8pt; border-bottom: 1px solid #ccc; font-size: 10pt; }
.jp-Cell { padding: 2pt 0 !important; }
.jp-RenderedImage { break-inside: avoid; }
.jp-RenderedMarkdown h1, .jp-RenderedMarkdown h2, .jp-RenderedMarkdown h3 { break-after: avoid; }
pre { white-space: pre-wrap !important; word-break: break-word; orphans: 4; widows: 4; }
.jp-RenderedImage img { max-width: 75% !important; }
a { color: #1a5fb4; }
</style>
"""

HEADING = re.compile(r"^\s*(#\s+.*|\*\*[^*]+\*\*)\s*$")


def run_notebook(path, work):
    """Run a copy of the notebook in `work`, alongside the data files from its folder."""
    folder = os.path.dirname(path)
    for f in os.listdir(folder):
        if not f.endswith(".ipynb") and os.path.isfile(os.path.join(folder, f)):
            shutil.copy(os.path.join(folder, f), work)
    copy = os.path.join(work, "run_" + os.path.basename(path))
    shutil.copy(path, copy)
    subprocess.run(["jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", "--allow-errors",
                    "--ExecutePreprocessor.timeout=600", copy], check=True, capture_output=True, cwd=work)
    return json.load(open(copy))


def tidy(nb, title, executed):
    nb["metadata"]["title"] = title
    cells = []
    for c in nb["cells"]:
        if c["cell_type"] == "code" and not "".join(c["source"]).strip():
            continue                                  # drop empty code cells
        if c["cell_type"] == "code" and not executed:
            c["outputs"] = []; c["execution_count"] = None
        for o in c.get("outputs", []):
            if o.get("output_type") == "error":       # just the final error line: no traceback or temp paths
                o["traceback"] = o["traceback"][-1:]
            if o.get("output_type") == "stream":      # long printouts: keep the start
                lines = "".join(o["text"]).split("\n")
                if len(lines) > 20:
                    o["text"] = "\n".join(lines[:10]) + f"\n… ({len(lines) - 10} more lines)\n"
        cells.append(c)
    # drop the notebook's own title line: the PDF title replaces it
    first = next(c for c in cells if c["cell_type"] == "markdown")
    lines = "".join(first["source"]).lstrip("\n").split("\n")
    if HEADING.match(lines[0]):
        first["source"] = "\n".join(lines[1:]).lstrip("\n")
    nb["cells"] = cells
    return nb


def to_pdf(nb, title, work, out_pdf):
    stem = os.path.join(work, "print")
    json.dump(nb, open(stem + ".ipynb", "w"), indent=1, ensure_ascii=False)
    subprocess.run(["jupyter", "nbconvert", "--to", "html", "--template", "lab", "--no-prompt", stem + ".ipynb"],
                   check=True, capture_output=True)
    html = open(stem + ".html").read().replace("</head>", PRINT_CSS + "</head>", 1)
    i = html.index(">", html.index("<body")) + 1
    html = html[:i] + f'<h1 class="doc-title">{title}</h1><p class="doc-sub">{SUBTITLE}</p>' + html[i:]
    open(stem + ".html", "w").write(html)
    if os.path.exists(stem + ".pdf"):
        os.remove(stem + ".pdf")
    # the time budget gives MathJax (loaded from the web) time to typeset any maths
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                    "--virtual-time-budget=15000", f"--print-to-pdf={stem}.pdf", "file://" + stem + ".html"],
                   capture_output=True, timeout=180)
    if not os.path.exists(stem + ".pdf"):
        return False
    shutil.copy(stem + ".pdf", out_pdf)
    return True


def main():
    if not os.path.exists(CHROME):
        sys.exit(f"Can't find Google Chrome at {CHROME}: set the CHROME environment variable to its path.")
    wanted = sys.argv[1:]
    for rel, title, executed in NOTEBOOKS:
        if wanted and not any(w in rel for w in wanted):
            continue
        path = os.path.join(REPO, rel)
        with tempfile.TemporaryDirectory() as work:
            nb = run_notebook(path, work) if executed else json.load(open(path))
            ok = to_pdf(tidy(nb, title, executed), title, work, path[:-6] + ".pdf")
        print(("made    " if ok else "FAILED  ") + rel[:-6] + ".pdf", flush=True)


if __name__ == "__main__":
    main()
