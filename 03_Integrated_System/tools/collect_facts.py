"""Collects verified numbers from the saved outputs into tools/facts.json (used by the presentations)."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ML = ROOT / "02_Machine_Learning_Project"; ART = ROOT / "04_Datasets_and_Artifacts"
T = ML / "Outputs" / "tables"
card = json.load(open(ART / "Saved_Model_Pipeline" / "model_card.json"))
tiers = pd.read_csv(T / "06_risk_tiers_test.csv")
val = pd.read_csv(T / "05_default_vs_tuned_validation.csv")
cv = pd.read_csv(T / "05_cross_validation.csv")
fwn = pd.read_csv(T / "04_with_without_new_features.csv")
abl = pd.read_csv(T / "06_ablation_no_balances.csv")
glob_ = pd.read_csv(ML / "XAI_Results" / "global_shap_importance.csv")
kpi = pd.read_csv(ART / "Dashboard_Data" / "kpi_summary.csv").iloc[0]
q = pd.read_csv(ART / "Processed_Datasets" / "investigation_queue.csv")
facts = {
    "model": card["model"], "test": card["test_metrics"], "thresholds": card["thresholds"],
    "val_pr_auc": card["validation_pr_auc"],
    "val_table": val[["algorithm", "version", "val_PR_AUC", "val_recall", "val_precision", "FN", "FP", "fit_s (1.94M rows)"]].round(4).to_dict("records"),
    "cv_table": cv[["algorithm", "version", "cv_PR_AUC_mean", "cv_PR_AUC_std"]].round(4).to_dict("records"),
    "with_without": fwn[["algorithm", "features", "val_PR_AUC", "FN", "FP"]].round(4).to_dict("records"),
    "tiers": tiers.round(4).fillna(0).to_dict("records"),
    "tier_policy": pd.read_csv(T / "06_tier_policy_validation.csv").round(4).fillna(0).to_dict("records"),
    "medium_used": bool(card["thresholds"].get("medium_used", True)),
    "ablation_pr_auc": float(abl.val_PR_AUC.iloc[1]), "ablation_recall": float(abl.val_recall.iloc[1]),
    "shap_top": glob_.head(8)[["feature", "mean_abs_SHAP"]].round(4).to_dict("records"),
    "kpi": {"rows": int(kpi.total_transactions), "fraud": int(kpi.fraud_transactions), "fraud_rate_pct": float(kpi.fraud_rate_pct),
            "fraud_amount": float(kpi.fraud_amount)},
    "queue": {"rows": int(len(q)), "high": int((q.tier == "High").sum()), "medium": int((q.tier == "Medium").sum()), "low": int((q.tier == "Low").sum())},
}
json.dump(facts, open(Path(__file__).parent / "facts.json", "w"), indent=1, default=float)
print(json.dumps({k: facts[k] for k in ["model", "test", "ablation_pr_auc", "queue"]}, indent=1, default=float))
