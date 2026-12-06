"""Run the project notebook top to bottom, as 'Restart Kernel -> Run All' would.

    python src/run_notebooks.py

The notebook is executed in a fresh kernel and saved with its outputs; a failing cell
(including a failing assert) stops the run and names the cell.
"""

from __future__ import annotations

import sys

import nbformat
from nbclient import NotebookClient

from paths import NOTEBOOKS, ensure_output_dirs

ORDER = ["final_project"]  # one notebook, parts 1-5 (import, cleaning, EDA, tests, models)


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
