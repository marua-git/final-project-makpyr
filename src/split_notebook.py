"""Cut the full notebook into five part notebooks (01-05), one per stage of the project.

    python src/split_notebook.py

notebooks/final_project.ipynb is the source; the part notebooks are copies of its cells with their
outputs. Each part starts with a short header and the same setup cell, and reads its input from
data/processed/, so it can also be run on its own (Restart Kernel -> Run All).
"""

from __future__ import annotations

import re

import nbformat

from paths import NOTEBOOKS

SOURCE = "final_project"
PARTS = ["01_ingest_profile", "02_clean", "03_transform_eda", "04_inference_tests", "05_models"]


def main():
    nb = nbformat.read(NOTEBOOKS / f"{SOURCE}.ipynb", as_version=4)
    header, setup = nb.cells[0], nb.cells[1]
    title = header.source.splitlines()[0]
    authors = next(line for line in header.source.splitlines() if line.startswith("Авторы"))
    # a part begins with the markdown cell "---\n# Часть N · ..."
    starts = [k for k, c in enumerate(nb.cells)
              if c.cell_type == "markdown" and re.match(r"---\s*\n# Часть \d", c.source)]
    assert len(starts) == len(PARTS), f"expected {len(PARTS)} parts, found {len(starts)}"
    for i, (name, start) in enumerate(zip(PARTS, starts), start=1):
        end = starts[i] if i < len(starts) else len(nb.cells)
        body = [nbformat.from_dict(c) for c in nb.cells[start:end]]
        body[0].source = re.sub(r"^---\s*\n", "", body[0].source)
        intro = nbformat.v4.new_markdown_cell(
            f"{title}\n\n**Итоговый проект по дисциплине ANL6301 «Introduction to Data Science»**  \n{authors}\n\n"
            f"Ноутбук {i} из {len(PARTS)}. Полная версия всех частей в одном файле: `{SOURCE}.ipynb`.")
        part = nbformat.v4.new_notebook(cells=[intro, nbformat.from_dict(setup), *body], metadata=nb.metadata)
        for k, c in enumerate(part.cells):
            c["id"] = f"{name[:2]}-{k:03d}"
        nbformat.write(part, NOTEBOOKS / f"{name}.ipynb")
        print(f"{name}.ipynb: {len(part.cells)} cells")


if __name__ == "__main__":
    main()
