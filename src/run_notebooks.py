"""Run notebooks 01-05 in order, top to bottom, as 'Restart Kernel -> Run All' would.

    python src/run_notebooks.py

Each notebook is executed in a fresh kernel and saved with its outputs; a failing cell
(including a failing assert) stops the run with the notebook name.
"""

from __future__ import annotations

import sys

import nbformat
from nbclient import NotebookClient

from paths import NOTEBOOKS, ensure_output_dirs

ORDER = ["01_ingest_profile", "02_clean", "03_transform_eda", "04_inference_tests", "05_models"]


def main():
    ensure_output_dirs()
    names = sys.argv[1:] or ORDER  # optional: run only the given notebooks
    for name in names:
        path = NOTEBOOKS / f"{name}.ipynb"
        print(f"running {path.name} ...", flush=True)
        nb = nbformat.read(path, as_version=4)
        NotebookClient(nb, timeout=900, kernel_name="python3",
                       resources={"metadata": {"path": str(NOTEBOOKS)}}).execute()
        nbformat.write(nb, path)
    print("all notebooks ran without errors")


if __name__ == "__main__":
    main()
