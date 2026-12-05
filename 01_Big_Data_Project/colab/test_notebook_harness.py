"""Runs every NON-Spark cell of the Colab notebook for real, in order, in a sandbox that mimics My Drive.

PySpark is not available in the build environment, so Spark objects are replaced by a recording stub,
and Spark-only cells are skipped. Their outputs are taken from the verified reference run
(same columns as the Spark output). This tests the notebook's Python logic, files, paths, plots,
evaluation tables, Power BI export logic, import verification and summary on the real data.

Usage: python colab/test_notebook_harness.py <notebook.ipynb> <sandbox_dir>
"""
import json, os, sys, types, traceback

if __name__ != "__main__":          # collected by pytest: this file is a command-line harness, not a test module
    import pytest
    pytest.skip("notebook harness is a script: python colab/test_notebook_harness.py <notebook.ipynb> <sandbox_dir>",
                allow_module_level=True)
if len(sys.argv) != 3:
    sys.exit("usage: python colab/test_notebook_harness.py <notebook.ipynb> <sandbox_dir>")
import matplotlib
matplotlib.use("Agg")
import pandas as pd

NB, SANDBOX = sys.argv[1], sys.argv[2]
REF = os.path.join(SANDBOX, "drive_MyDrive", "FraudLens_AI", "01_Big_Data_Project")  # filled after the bundle is extracted
DASH = os.path.join(SANDBOX, "drive_MyDrive", "FraudLens_AI", "04_Datasets_and_Artifacts", "Dashboard_Data")
Q = {"pandas": [], "collect": [], "array": []}


class Stub:
    def __init__(self, name="stub"): self._n = name
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        return Stub(k)
    def __call__(self, *a, **k):
        if self._n == "toPandas": return Q["pandas"].pop(0)
        if self._n == "collect": return Q["collect"].pop(0) if Q["collect"] else []
        if self._n == "toArray": return Q["array"].pop(0)
        return Stub(self._n + "()")
    def __iter__(self): return iter([])
    def __getitem__(self, k): return Stub("item")
    def __bool__(self): return True
    def __format__(self, spec): return "<spark>"
    def __repr__(self): return "<spark>"
    def _op(self, *a): return Stub("op")
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = __and__ = __or__ = __invert__ = _op
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = _op
    __hash__ = object.__hash__


class StubModule(types.ModuleType):
    def __getattr__(self, k):
        if k.startswith("__"): raise AttributeError(k)
        return Stub(k)


for m in ["pyspark", "pyspark.sql", "pyspark.sql.types", "pyspark.sql.functions", "pyspark.ml", "pyspark.ml.feature",
          "pyspark.ml.stat", "pyspark.ml.classification", "pyspark.ml.evaluation", "pyspark.ml.functions"]:
    sys.modules[m] = StubModule(m)
sys.modules["pyspark"].__version__ = "stub"
ipy = types.ModuleType("IPython"); ipyd = types.ModuleType("IPython.display")
ipy.version_info = (8, 0, 0); ipy.get_ipython = lambda: None
ipyd.display = lambda *a, **k: print(*[x.to_string() if hasattr(x, "to_string") else x for x in a])
sys.modules["IPython"], sys.modules["IPython.display"] = ipy, ipyd

nb = json.load(open(NB))
code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
os.chdir(SANDBOX)
ns = {"display": ipyd.display, "__name__": "__main__"}
SKIP = {9: "Spark profiling actions", 10: "Spark processing demo", 12: "Spark Parquet write",
        14: "Spark SQL execution", 15: "live Spark SQL demo", 27: "MLlib training", 30: "reload + live scoring with Spark",
        35: "11c Spark Window export of destination history"}


def rr(name):   # reference result table (same columns as the Spark output)
    return pd.read_csv(os.path.join(REF, "reports", "reference_results", f"{name}.csv"))


def before(i):
    if i == 6: ns["spark"].version = "3.5.3 (stub)"
    if i == 16:   # Spark SQL results -> stubs that return the reference tables
        class SQLStub(Stub):
            def __init__(self, name): super().__init__("sql"); self.q = name
            def toPandas(self): return rr(self.q)
        ns["SQL"] = {q: SQLStub(q) for q in ["q01_overall_kpis", "q02_by_type", "q03_by_step", "q04_by_hour", "q05_by_day",
                                             "q06_by_amount_bucket", "q07_suspicious_patterns", "q08_flagged_vs_actual",
                                             "q09_fraud_amount_stats", "q10_dest_type", "q11_join_destination_concentration",
                                             "q12_join_type_benchmark"]}
        ns["df"] = Stub("df")
        ns["write_single_csv"] = lambda sdf, path, parquet_path=None: None
    eda = os.path.join(REF, "data", "processed", "eda")
    if i == 18: Q["pandas"].append(pd.read_csv(os.path.join(eda, "amount_hist.csv")))
    if i == 21: Q["pandas"].append(pd.read_csv(os.path.join(eda, "balance_patterns.csv")))
    if i == 22: Q["pandas"].append(pd.read_csv(os.path.join(eda, "sample_points.csv")))
    if i == 23:
        c = pd.read_csv(os.path.join(eda, "corr_matrix.csv")).pivot(index="feature_x", columns="feature_y", values="corr")
        cols = ns["CORR_COLS"] if "CORR_COLS" in ns else None
        order = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "orig_balance_diff",
                 "dest_balance_diff", "error_balance_orig", "error_balance_dest", "hour_of_day", "isFraud"]
        Q["array"].append(c.loc[order, order].values)
    if i == 25:
        card = json.load(open(os.path.join(REF, "models", "reference", "model_card.json")))
        Q["collect"].append([{"split": s, "label": float(k), "count": int(v)} for s, d in card["split_sizes"].items() for k, v in d.items()])
    if i == 28:   # RESULTS rebuilt from the reference model tables, in the exact structure section 9 writes
        mt = pd.read_csv(os.path.join(DASH, "model_metrics.csv"))
        cv = pd.read_csv(os.path.join(DASH, "model_curves.csv"))
        fi = pd.read_csv(os.path.join(DASH, "feature_importance.csv"))
        Pn, Nn = 1629, 551785
        R = {}
        for _, r in mt[mt.threshold_type == "tuned_on_validation"].iterrows():
            c = cv[(cv.model == r.model) & (cv.feature_set == r.feature_set)]
            curve = [ns["counts_to_metrics"](int(round(x.recall * Pn)), int(round(x.fpr * Nn)), Nn - int(round(x.fpr * Nn)),
                                             Pn - int(round(x.recall * Pn)), round(float(x.threshold), 2)) for x in c.itertuples()]
            f_ = fi[(fi.model == r.model) & (fi.feature_set == r.feature_set)]
            R[f"{r.feature_set}|{r.model}"] = {"model": r.model, "feature_set": r.feature_set, "threshold": round(float(r.threshold), 2),
                "validation": {"pr_auc": r.validation_pr_auc, "roc_auc": None}, "test_auc": {"roc_auc": r.roc_auc, "pr_auc": r.pr_auc},
                "train_auc": {"pr_auc": r.train_pr_auc}, "test_curve": curve,
                "importance": [{"feature": x.feature, "importance": x.importance, "rank": int(x["rank"])} for _, x in f_.iterrows()],
                "seconds": 0}
        ns["RESULTS"] = R
    if i == 31:
        ns["PRED_BY_TYPE"] = Stub("pred_by_type")


results = []
for i, src in enumerate(code, 1):
    if i in SKIP:
        results.append((i, "SKIPPED", SKIP[i])); continue
    try:
        before(i)
        exec(compile(src, f"cell{i}", "exec"), ns)
        results.append((i, "OK", src.splitlines()[0][:70]))
    except Exception as e:
        results.append((i, "FAIL", f"{type(e).__name__}: {e}"))
        traceback.print_exc()
print("\n================ HARNESS SUMMARY ================")
for r in results:
    print(f"cell {r[0]:>2}  {r[1]:<8} {r[2]}")
print("FAILED:", [r[0] for r in results if r[1] == "FAIL"] or "none")
