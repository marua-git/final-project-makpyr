"""Run the project notebook top to bottom, as 'Restart Kernel -> Run All' would, then cut it into parts.

    python src/run_notebooks.py           # final_project.ipynb, then notebooks 01-05 (src/split_notebook.py)
    python src/run_notebooks.py 02_clean  # run only the given notebooks

The notebook is executed in a fresh kernel and saved with its outputs; a failing cell
(including a failing assert) stops the run and names the cell.
"""

from __future__ import annotations

import sys

import nbformat
from nbclient import NotebookClient

import split_notebook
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
    if not sys.argv[1:]:
        split_notebook.main()  # part notebooks 01-05 = cells of the full notebook, with its outputs
    print("all notebooks ran without errors")


if __name__ == "__main__":
    main()
