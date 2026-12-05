"""Builds an .ipynb from cell parts and EXECUTES it, embedding the real outputs (stdout, tables, figures).

Usage: python build_and_run.py <parts_module_last> <output.ipynb> <working_dir> [--no-run]
(Jupyter/nbconvert are not available in the build environment; this executor runs every code cell in order
in one namespace, exactly like 'Run all', and fails loudly on the first error.)"""
import base64, contextlib, importlib, io, json, os, sys, time, traceback, types
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

parts_mod, out_path, workdir = sys.argv[1], sys.argv[2], sys.argv[3]
run = "--no-run" not in sys.argv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
cells = importlib.import_module(parts_mod).CELLS

CURRENT = []
def _display(*objs, **kw):
    import pandas as pd
    for o in objs:
        if isinstance(o, (pd.DataFrame, pd.Series)):
            frame = o.to_frame() if isinstance(o, pd.Series) else o
            CURRENT.append({"output_type": "display_data", "metadata": {},
                            "data": {"text/html": frame.to_html(max_rows=40, float_format=lambda v: f"{v:,.4f}"),
                                     "text/plain": frame.to_string(max_rows=40)}})
        else:
            CURRENT.append({"output_type": "display_data", "metadata": {}, "data": {"text/plain": str(o)}})
def _show(*a, **k):
    for num in plt.get_fignums():
        fig = plt.figure(num); buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=90, bbox_inches="tight", facecolor="white")
        CURRENT.append({"output_type": "display_data", "metadata": {},
                        "data": {"image/png": base64.b64encode(buf.getvalue()).decode(), "text/plain": "<Figure>"}})
    plt.close("all")
plt.show = _show
ipy = types.ModuleType("IPython"); ipyd = types.ModuleType("IPython.display")
ipy.version_info = (8, 0, 0); ipy.get_ipython = lambda: None; ipyd.display = _display
sys.modules.setdefault("IPython", ipy); sys.modules["IPython.display"] = ipyd

nb_cells, ns, n_exec = [], {"__name__": "__main__"}, 0
os.chdir(workdir)
t_all = time.time()
RETRY = "/tmp/nb_retry"          # --wait-on-error: after a failure, fix the source, then `touch /tmp/nb_retry`
wait_on_error = "--wait-on-error" in sys.argv


def reload_cells():
    """Re-import the parts modules (after a source fix) and return the new cell list."""
    for name in [m for m in list(sys.modules) if m.startswith("ml_part") or m.startswith("int_parts")]:
        del sys.modules[name]
    return importlib.import_module(parts_mod).CELLS


idx = 0
while idx < len(cells):
    kind, src = cells[idx]
    c = {"cell_type": kind, "metadata": {}, "source": src.strip("\n").splitlines(keepends=True)}
    if kind == "code":
        c.update({"execution_count": None, "outputs": []})
        if run:
            CURRENT.clear(); buf = io.StringIO(); t0 = time.time()
            try:
                with contextlib.redirect_stdout(buf):
                    exec(compile(src, f"<cell {n_exec + 1}>", "exec"), ns)
                _show()
            except Exception as e:
                tb = traceback.format_exc()
                print(buf.getvalue()); print(tb, file=sys.stderr, flush=True)
                if not wait_on_error:
                    sys.exit(f"Cell {n_exec + 1} failed: {e}")
                # Like fixing a cell in Jupyter and re-running it: same kernel state, corrected source.
                print(f"Cell {n_exec + 1} failed: {e}. Waiting for {RETRY} ...", file=sys.stderr, flush=True)
                plt.close("all")
                while not os.path.exists(RETRY):
                    time.sleep(3)
                os.remove(RETRY); cells = reload_cells()
                print(f"retrying cell {n_exec + 1} with reloaded source", flush=True)
                continue
            n_exec += 1
            outs = []
            if buf.getvalue():
                outs.append({"output_type": "stream", "name": "stdout", "text": buf.getvalue().splitlines(keepends=True)})
            # keep display order roughly: stdout first, then displays/figures
            outs += list(CURRENT)
            c["outputs"], c["execution_count"] = outs, n_exec
            print(f"cell {n_exec:>2} ok ({time.time()-t0:6.1f}s) {src.strip().splitlines()[0][:70]}", flush=True)
    nb_cells.append(c)
    idx += 1
nb = {"cells": nb_cells, "nbformat": 4, "nbformat_minor": 5,
      "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                   "language_info": {"name": "python"}, "colab": {"provenance": [], "toc_visible": True}}}
json.dump(nb, open(out_path, "w"), indent=1, ensure_ascii=False)
print(f"wrote {out_path}; total {time.time()-t_all:.0f}s")
