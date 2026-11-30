"""Build and verify the CS5005 G14 E4 submission.  Joint work.

Usage (from the repository root):
    python code/package.py [--out DIR]

1. Packs CS5005_G14_E4_Submission.zip with exactly report/, code/, data/,
   results/, slides/ and README.md at the ZIP root (no enclosing folder, no
   caches or LaTeX build intermediates).
2. Extracts it into a fresh temporary directory and, there:
     - re-runs run_all.py and checks that measurements.csv is reproduced byte for byte,
     - runs check_all.py (all output checks must pass),
     - compiles report/main.tex twice with pdflatex.
3. Copies the freshly compiled PDF to CS5005_G14_E4_Report.pdf next to the ZIP.
Default output directory: the folder that contains this repository.
"""
import argparse
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP_NAME = "CS5005_G14_E4_Submission.zip"
PDF_NAME = "CS5005_G14_E4_Report.pdf"
TOP_LEVEL = {"report", "code", "data", "results", "slides", "README.md"}
REQUIRED = ["README.md", "report/main.tex", "slides/presentation.pdf",
            "data/manifest.csv", "results/measurements.csv", "results/checks.csv",
            "code/codecs_supplied.py", "code/rle.py", "code/lz77.py"]
SKIP_DIRS = {"__pycache__", ".git", ".vscode"}
SKIP_EXT = {".aux", ".log", ".out", ".toc", ".fls", ".fdb_latexmk", ".synctex.gz",
            ".nav", ".snm", ".vrb", ".bbl", ".blg", ".pyc"}


def collect():
    """Return sorted ZIP-relative paths to include."""
    files = ["README.md"]
    for top in ("report", "code", "data", "results"):
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, top)):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in filenames:
                rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace(os.sep, "/")
                if os.path.splitext(fn)[1] in SKIP_EXT or fn.endswith(".synctex.gz"):
                    continue
                if rel == "report/main.pdf":       # the report PDF is submitted separately
                    continue
                files.append(rel)
    files.append("slides/presentation.pdf")    # slides: only the required PDF
    return sorted(files)


def run(cmd, cwd, label):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    ok = r.returncode == 0
    print(f"  [{'ok' if ok else 'FAIL'}] {label}")
    if not ok:
        print((r.stdout + r.stderr)[-1500:])
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.dirname(ROOT))
    out_dir = os.path.abspath(ap.parse_args().out)

    missing = [p for p in REQUIRED if not os.path.exists(os.path.join(ROOT, p))]
    if missing:
        sys.exit(f"missing required files: {missing}")

    files = collect()
    zip_path = os.path.join(out_dir, ZIP_NAME)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(ROOT, rel), rel)
    print(f"wrote {zip_path}: {len(files)} files, {os.path.getsize(zip_path) / 1024:.0f} KiB")

    ok = True
    with tempfile.TemporaryDirectory(prefix="e4_fresh_") as tmp:
        with zipfile.ZipFile(zip_path) as z:
            names = z.namelist()
            tops = {n.split("/")[0] for n in names}
            bad = [n for n in names if "__pycache__" in n or os.path.splitext(n)[1] in SKIP_EXT]
            z.extractall(tmp)
        layout_ok = tops == TOP_LEVEL and not bad
        print(f"  [{'ok' if layout_ok else 'FAIL'}] ZIP root is exactly {sorted(TOP_LEVEL)}; "
              f"no caches/build files")
        ok &= layout_ok

        saved = os.path.join(tmp, "measurements_saved.csv")
        shutil.copy(os.path.join(tmp, "results", "measurements.csv"), saved)
        ok &= run([sys.executable, "code/run_all.py"], tmp, "run_all.py on the fresh copy")
        same = filecmp.cmp(saved, os.path.join(tmp, "results", "measurements.csv"), shallow=False)
        print(f"  [{'ok' if same else 'FAIL'}] measurements.csv reproduced byte for byte")
        ok &= same
        os.remove(saved)
        ok &= run([sys.executable, "code/check_all.py"], tmp, "check_all.py (all output checks)")

        rep = os.path.join(tmp, "report")
        tex = [shutil.which("pdflatex") or "pdflatex", "-interaction=nonstopmode",
               "-halt-on-error", "main.tex"]
        built = run(tex, rep, "pdflatex pass 1") and run(tex, rep, "pdflatex pass 2")
        ok &= built
        if built:
            shutil.copy(os.path.join(rep, "main.pdf"), os.path.join(out_dir, PDF_NAME))
            print(f"wrote {os.path.join(out_dir, PDF_NAME)} (compiled from the ZIP's report/)")

    print("PACKAGE OK" if ok else "PACKAGE HAS PROBLEMS - do not upload")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
