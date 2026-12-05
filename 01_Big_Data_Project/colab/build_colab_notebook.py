"""Assembles colab/BigData_Fraud_Detection_Colab.ipynb from nb_part1-3.py.   Run: python colab/build_colab_notebook.py"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nb_part1                      # noqa: E402
import nb_part2, nb_part3           # noqa: E402,F401  (they append to nb_part1.CELLS)

cells = []
for kind, src in nb_part1.CELLS:
    c = {"cell_type": kind, "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
    cells.append(c)
nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 0,
      "metadata": {"colab": {"provenance": [], "toc_visible": True, "name": "01_Big_Data_Analytics.ipynb"},
                   "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}}}
out = HERE.parent / "01_Big_Data_Analytics.ipynb"
out.write_text(json.dumps(nb, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"wrote {out}: {len(cells)} cells ({sum(c['cell_type'] == 'code' for c in cells)} code)")
