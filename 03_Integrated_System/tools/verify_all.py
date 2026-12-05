"""Collects the verification evidence into 05_Documentation_and_Demo/verification_results.json.

Re-runs the cross-component consistency checks and summarises the test logs in Test_Evidence/.
Usage: python 03_Integrated_System/tools/verify_all.py [path/to/COMPLETE.zip]"""
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "03_Integrated_System" / "Streamlit_App"))
import app_logic as AL  # noqa: E402

EV = ROOT / "05_Documentation_and_Demo" / "Test_Evidence"
DASH = ROOT / "04_Datasets_and_Artifacts" / "Dashboard_Data"
res = {}


def last_line(name):
    p = EV / name
    if not p.exists():
        return "log not found"
    lines = [ln for ln in p.read_text(errors="ignore").splitlines() if ln.strip()]
    return lines[-1] if lines else "empty log"


art = AL.load_artifacts()
card = art["card"]
kpi = pd.read_csv(DASH / "kpi_summary.csv").iloc[0]
fact = pd.read_csv(DASH / "fact_transactions_agg.csv")
res["Power BI fact total = KPI table (6,362,620; pandas reference run until Spark runs)"] = bool(int(fact.txn_count.sum()) == int(kpi.total_transactions) == 6362620)
res["Power BI fraud total = 8,213"] = bool(int(fact.loc[fact.isFraud == 1, "txn_count"].sum()) == 8213)
ft = pd.read_csv(DASH / "ml_final_test_metrics.csv").iloc[0]
res["Power BI ML test metrics = model card"] = bool(abs(ft.recall - card["test_metrics"]["recall"]) < 1e-12 and int(ft.fp) == card["test_metrics"]["fp"])
tiers_pbi = pd.read_csv(DASH / "ml_risk_tiers.csv")
tiers_nb = pd.read_csv(ROOT / "02_Machine_Learning_Project" / "Outputs" / "tables" / "06_risk_tiers_test.csv")
res["Power BI risk tiers = notebook tier table"] = bool((tiers_pbi.transactions.values == tiers_nb.transactions.values).all())
q = art["queue"]
v, probs = AL.validate_transactions(q[AL.REQUIRED + AL.OPTIONAL]); v.index = q.index
sc = AL.score_transactions(v, art, known_history=art["qhist"])
res["App re-scores ALL queue rows like the notebook (max |diff| < 1e-9)"] = bool(np.abs(sc.risk_score.values - q.risk_score.values).max() < 1e-9)
res["App tiers = queue tiers (all rows)"] = bool((sc.tier.values == q.tier.values).all())
res["Feature schema: app = saved model (19 shared features + amount z-score learned in the pipeline = 20 model inputs)"] = bool(list(art["schema"]["model_features"]) == list(AL.FE.FEATURES) and len(AL.FE.FEATURES) == 19)
res["ML notebook execution"] = last_line("ml_notebook_execution.log")
res["Integrated notebook execution"] = last_line("integrated_notebook_execution.log")
res["pytest, all suites (skips = Spark / real Streamlit absent here)"] = last_line("pytest_all.log").strip("= ")
res["Big Data notebook harness (non-Spark cells, full data)"] = last_line("big_data_notebook_harness.log")
if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
    z = zipfile.ZipFile(sys.argv[1])
    bad = z.testzip()
    names = z.namelist()
    res["ZIP integrity (testzip)"] = "OK" if bad is None else f"corrupt member {bad}"
    res["ZIP contains no raw dataset / caches"] = not any(n.endswith(".csv") and "PS_2017" in n or "__pycache__" in n for n in names)
    res["ZIP member count"] = len(names)
out = ROOT / "05_Documentation_and_Demo" / "verification_results.json"
json.dump(res, open(out, "w"), indent=1)
for k, val in res.items():
    ok = val is not False and not ("FAILED" in str(val) and "FAILED: none" not in str(val))
    print(f"{'✅' if ok else '❌'} {k}: {val}")
