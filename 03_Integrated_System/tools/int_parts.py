CELLS = []
M = lambda s: CELLS.append(("markdown", s))  # noqa: E731
P = lambda s: CELLS.append(("code", s))      # noqa: E731

M(r"""# 🔗 Integrated Pipeline Demo: Payment Fraud Investigation Assistant
A **short, fast** notebook (about 1 minute, nothing is retrained) that shows how the two course projects form one system:

`PaySim CSV → Spark (Big Data project) → shared features → saved ML pipeline → risk ranking → SHAP reasons → human review → Power BI`

Run it after `01_Big_Data_Analytics.ipynb` and `02_Machine_Learning.ipynb`, or directly from the ZIP: the saved artifacts are included.""")
P(r"""import sys, json, os, tempfile
from pathlib import Path
IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    from google.colab import drive; drive.mount("/content/drive")
    ROOT = Path("/content/drive/MyDrive/FraudLens_AI")
    os.system(f"{sys.executable} -m pip install -q 'scikit-learn==1.9.1'")
else:
    ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "04_Datasets_and_Artifacts").exists())
sys.path.insert(0, str(ROOT / "03_Integrated_System" / "Streamlit_App"))
import numpy as np, pandas as pd
from IPython.display import display
import app_logic as AL                      # the SAME code the Streamlit app runs
DASH = ROOT / "04_Datasets_and_Artifacts" / "Dashboard_Data"
print("Project root:", ROOT)""")
M(r"""## 1 · The data and its scale (from the Big Data project's outputs)""")
P(r"""kpi = pd.read_csv(DASH / "kpi_summary.csv").iloc[0]
types = pd.read_csv(DASH / "type_summary.csv")
print(f"Transactions in the Big Data outputs: {int(kpi.total_transactions):,} | fraud: {int(kpi.fraud_transactions):,} "
      f"({kpi.fraud_rate_pct:.4f} %) | total amount {kpi.total_amount/1e12:.3f} trillion")
display(types[["type", "txn_count", "fraud_count", "fraud_rate_pct"]])
runlog = ROOT / "01_Big_Data_Project" / "reports" / "colab_run_log.json"
print("Provenance of these tables:", "written by the Spark notebook (Colab run log present)" if runlog.exists()
      else "pandas REFERENCE pipeline (same definitions). The Spark notebook has not been run in this copy yet; "
           "its Section 11 re-writes them and checks them against these values")
hist_parquet = ROOT / "04_Datasets_and_Artifacts" / "Processed_Datasets" / "dest_step_history.parquet"
print("Spark → ML hand-over file (dest_step_history.parquet):", "present ✅" if hist_parquet.exists()
      else "not yet produced here (run notebook 01 Section 11c in Colab); the ML notebook then computed the identical table with the shared feature module")""")
M(r"""## 2 · The saved ML pipeline: same schema, no retraining""")
P(r"""art = AL.load_artifacts()                  # also asserts: app feature schema == saved model schema
card, tiers = art["card"], art["tiers"]
print("Final model:", card["model"], "| selected by", card["selection"])
print("Pipeline steps:", [name for name, _ in art["pipe"].steps])
print("Model features:", len(art["schema"]["model_features"]), "+", art["schema"]["pipeline_adds"])
print("Risk tiers (validation-based):", {k: round(v, 5) for k, v in tiers.items() if isinstance(v, float)})
print("Test metrics:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in card["test_metrics"].items()})""")
M(r"""## 3 · Score and rank new transactions (validation → features → pipeline → tier)""")
P(r"""new = pd.DataFrame([
    {"step": 300, "type": "TRANSFER", "amount": 250000.0, "nameOrig": "C900000001", "oldbalanceOrg": 250000.0, "newbalanceOrig": 0.0,
     "nameDest": "C800000001", "oldbalanceDest": 0.0, "newbalanceDest": 0.0},
    {"step": 300, "type": "CASH_OUT", "amount": 12000.0, "nameOrig": "C900000002", "oldbalanceOrg": 85000.0, "newbalanceOrig": 73000.0,
     "nameDest": "C800000002", "oldbalanceDest": 40000.0, "newbalanceDest": 52000.0},
    {"step": 301, "type": "CASH_OUT", "amount": 250000.0, "nameOrig": "C900000003", "oldbalanceOrg": 0.0, "newbalanceOrig": 0.0,
     "nameDest": "C800000001", "oldbalanceDest": 0.0, "newbalanceDest": 250000.0},
    {"step": 302, "type": "PAYMENT", "amount": 99.0, "nameOrig": "C900000004", "oldbalanceOrg": 500.0, "newbalanceOrig": 401.0,
     "nameDest": "M700000001", "oldbalanceDest": 0.0, "newbalanceDest": 0.0},
    {"step": 302, "type": "BITCOIN", "amount": -5, "nameOrig": "C900000005", "oldbalanceOrg": 1.0, "newbalanceOrig": 1.0,
     "nameDest": "C800000003", "oldbalanceDest": 0.0, "newbalanceDest": 0.0}])
valid, problems = AL.validate_transactions(new)
print("Validation problems (rejected rows are not scored):"); display(pd.DataFrame(problems))
scored = AL.score_transactions(valid, art)
display(scored[["step", "type", "amount", "nameDest", "risk_score", "tier", "predicted_suspicious", "model_note"]])""")
M(r"""**What happened:** the invalid row (unknown type *and* negative amount) was rejected with readable messages. PAYMENT is out of scope (no fraud of that type exists in the training data). The account-draining TRANSFER to a brand-new destination ranks first. The CASH_OUT in step 301 is to the **same destination** that received the transfer one step earlier, so its sequence features (`dest_prior_txn_count = 1`, `dest_steps_since_last = 1`) were computed from the batch itself.""")
M(r"""## 4 · Why? Individual SHAP explanations (exact TreeSHAP)""")
P(r"""sv, Xt, reasons = AL.explain_rows(scored, art)
for idx in scored.index[scored.risk_score.notna()]:
    r = scored.loc[idx]
    print(f"\n{r.type} {r.amount:,.0f} → risk score {r.risk_score:.4f} ({r.tier})")
    for x in reasons[idx][:4]:
        print(f"   {'▲' if x['shap'] > 0 else '▼'} {x['reason']}  [{x['direction']}, SHAP {x['shap']:+.3f}]")
ex = art["explainer"]
print(f"\nLocal accuracy check: max |base + ΣSHAP − model output| = "
      f"{np.abs(sv.sum(axis=1).values + ex.expected_value - ex.model_output(Xt)).max():.1e}")""")
M(r"""## 5 · The investigation queue and false alarms (the *Watch* item)""")
P(r"""q = art["queue"]
print(f"Queue: {len(q):,} unseen test transactions → " + ", ".join(f"{t}: {(q.tier == t).sum():,}" for t in ["High", "Medium", "Low"]))
display(q.head(5)[["transaction_ref", "risk_score", "tier", "type", "amount", "reason_1"]])
tiers_tab = pd.read_csv(DASH / "ml_risk_tiers.csv")
display(tiers_tab[["tier", "transactions", "actual_fraud", "false_alarms", "precision_in_tier", "cumulative_recall"]])""")
M(r"""## 6 · Human review (same functions as the app's review panel)""")
P(r"""AL.REVIEW_LOG = Path(tempfile.gettempdir()) / "demo_review_log.csv"     # demo only: do not touch the real log
if AL.REVIEW_LOG.exists(): AL.REVIEW_LOG.unlink()
ref = q.transaction_ref.iloc[0]
AL.save_review(ref, "Under review", "demo-investigator", "Whole balance moved to a first-contact destination.", float(q.risk_score.iloc[0]), q.tier.iloc[0])
AL.save_review(ref, "Escalated", "demo-investigator", "Pattern matches account takeover; escalated to the fraud team.", float(q.risk_score.iloc[0]), q.tier.iloc[0])
log = AL.load_reviews(); display(log)
print("Current status:", AL.latest_status(log)[ref], "(a model score is never treated as confirmed fraud: a human decides)")""")
M(r"""## 7 · Consistency checks across the integrated system""")
P(r"""checks = []
fact = pd.read_csv(DASH / "fact_transactions_agg.csv")
checks.append(("Power BI fact table total == Spark SQL KPI", int(fact.txn_count.sum()) == int(kpi.total_transactions)))
checks.append(("Power BI fraud total == 8,213", int(fact.loc[fact.isFraud == 1, "txn_count"].sum()) == 8213))
ft = pd.read_csv(DASH / "ml_final_test_metrics.csv").iloc[0]
checks.append(("Power BI ML metrics == model card", abs(ft.recall - card["test_metrics"]["recall"]) < 1e-12 and int(ft.fp) == card["test_metrics"]["fp"]))
pa = pd.read_csv(DASH / "ml_test_predictions_agg.csv")
checks.append(("Power BI test predictions TP/FP/FN == model card",
               all(int(pa.loc[pa.outcome == o, "transactions"].sum()) == card["test_metrics"][o.lower()] for o in ["TP", "FP", "FN"])))
samp = q.sample(300, random_state=0)
v, _ = AL.validate_transactions(samp[AL.REQUIRED + AL.OPTIONAL]); v.index = samp.index
re_scored = AL.score_transactions(v, art, known_history=art["qhist"])
checks.append(("App re-scores queue rows exactly like the ML notebook", np.abs(re_scored.loc[samp.index, "risk_score"].values - samp.risk_score.values).max() < 1e-9))
checks.append(("Queue tiers agree with the validation thresholds", (AL.score_transactions(v, art, known_history=art["qhist"]).loc[samp.index, "tier"].values == samp.tier.values).all()))
res = pd.DataFrame(checks, columns=["check", "passed"]); display(res)
assert res.passed.all(), "integration check failed"
print("✅ All integration checks passed")""")
M(r"""## 8 · Launch the two front-ends
* **Streamlit Investigation Assistant** (individual transactions, human review), from the project root on your PC:
  `pip install -r 05_Documentation_and_Demo/requirements.txt` then `streamlit run 03_Integrated_System/Streamlit_App/app.py`
* **Power BI** (aggregated analytics) in Power BI Desktop on Windows: follow `03_Integrated_System/Power_BI/powerbi_guide.md`. The `DataFolder` parameter points to `04_Datasets_and_Artifacts/Dashboard_Data/`.

**Division of responsibility:** Power BI answers *"how much fraud, where, when, and how good is the model overall?"*. The Streamlit app answers *"is this particular transaction suspicious, why, and what did the investigator decide?"*.""")
