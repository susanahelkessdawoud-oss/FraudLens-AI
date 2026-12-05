"""Investigation Assistant: application logic (no Streamlit imports, so it is unit-testable).

Uses the SAME feature code (fraud_assistant.features) and the SAME saved pipeline as the ML notebook,
so app inputs are transformed exactly like the training data.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parents[1]
sys.path.insert(0, str(ROOT / "02_Machine_Learning_Project" / "Source_Code"))
from fraud_assistant import features as FE  # noqa: E402
from fraud_assistant import xai as XAI      # noqa: E402

ART = ROOT / "04_Datasets_and_Artifacts"
MODEL_DIR = ART / "Saved_Model_Pipeline"
QUEUE_CSV = ART / "Processed_Datasets" / "investigation_queue.csv"
QUEUE_HISTORY_CSV = ART / "Processed_Datasets" / "queue_destination_history.csv"
TABLES = ROOT / "02_Machine_Learning_Project" / "Outputs" / "tables"
XAI_DIR = ROOT / "02_Machine_Learning_Project" / "XAI_Results"
REVIEW_LOG = APP_DIR / "review_log.csv"

REQUIRED = ["step", "type", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
OPTIONAL = ["nameOrig", "nameDest"]
NUMERIC = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]
MAX_VALUE = 1e11            # far above anything in PaySim (max amount ≈ 9.2e7, max balance ≈ 3.6e8)
REVIEW_STATUSES = ["New", "Under review", "Reviewed – no fraud found", "Escalated"]
DISCLAIMER = ("Risk scores are model outputs on SYNTHETIC PaySim data. A high score means 'worth investigating', "
              "not 'confirmed fraud'. Scores are not calibrated probabilities.")


# ------------------------------------------------------------------ artifacts
def load_artifacts():
    pipe = joblib.load(MODEL_DIR / "fraud_pipeline.joblib")
    schema = json.load(open(MODEL_DIR / "feature_schema.json"))
    tiers = json.load(open(MODEL_DIR / "risk_tiers.json"))
    card = json.load(open(MODEL_DIR / "model_card.json"))
    queue = pd.read_csv(QUEUE_CSV)
    qhist = pd.read_csv(QUEUE_HISTORY_CSV) if QUEUE_HISTORY_CSV.exists() else None
    explainer = XAI.TreeExplainer(pipe)
    assert list(schema["model_features"]) == FE.FEATURES, "feature schema mismatch between app and saved model"
    return {"pipe": pipe, "schema": schema, "tiers": tiers, "card": card, "queue": queue, "qhist": qhist, "explainer": explainer}


# ------------------------------------------------------------------ validation
def validate_transactions(df: pd.DataFrame):
    """Returns (valid_rows, problems). problems = list of dicts {row, field, message}. Never raises on bad input."""
    problems = []
    if df is None or len(df) == 0:
        return pd.DataFrame(), [{"row": "-", "field": "-", "message": "No transactions were provided."}]
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    missing_cols = [c for c in REQUIRED if c not in df.columns]
    if missing_cols:
        return pd.DataFrame(), [{"row": "-", "field": ", ".join(missing_cols),
                                 "message": f"Required column(s) missing: {', '.join(missing_cols)}. "
                                            f"Expected columns: {', '.join(REQUIRED + OPTIONAL)}."}]
    bad = pd.Series(False, index=df.index)
    for c in REQUIRED:
        miss = df[c].isna() | (df[c].astype(str).str.strip() == "")
        for i in df.index[miss]:
            problems.append({"row": int(i) + 1, "field": c, "message": f"'{c}' is missing (required)."})
        bad |= miss
    for c in NUMERIC + ["step"]:
        num = pd.to_numeric(df[c], errors="coerce")
        nonnum = num.isna() & df[c].notna() & (df[c].astype(str).str.strip() != "")
        for i in df.index[nonnum]:
            problems.append({"row": int(i) + 1, "field": c, "message": f"'{c}' must be a number (got '{df.at[i, c]}')."})
        bad |= nonnum
        df[c] = num
    for c in NUMERIC:
        neg = df[c] < 0
        big = df[c] > MAX_VALUE
        inf = ~np.isfinite(df[c].fillna(0))
        for i in df.index[neg]:
            problems.append({"row": int(i) + 1, "field": c, "message": f"'{c}' cannot be negative ({df.at[i, c]:,.2f})."})
        for i in df.index[big | inf]:
            problems.append({"row": int(i) + 1, "field": c, "message": f"'{c}' is outside the plausible range (0 – {MAX_VALUE:,.0f})."})
        bad |= neg | big | inf
    step_bad = df["step"].notna() & ((df["step"] < 1) | (df["step"] % 1 != 0))
    for i in df.index[step_bad]:
        problems.append({"row": int(i) + 1, "field": "step", "message": "'step' must be a whole number ≥ 1 (1 step = 1 simulated hour)."})
    bad |= step_bad
    df["type"] = df["type"].astype(str).str.strip().str.upper()
    unknown = ~df["type"].isin(FE.ALL_TYPES) & ~df["type"].isin(["", "NAN", "NONE"])
    for i in df.index[unknown]:
        problems.append({"row": int(i) + 1, "field": "type",
                         "message": f"Unknown transaction type '{df.at[i, 'type']}'. Allowed: {', '.join(FE.ALL_TYPES)}."})
    bad |= unknown
    for c in OPTIONAL:
        if c not in df.columns:
            df[c] = np.nan
    df["nameOrig"] = df["nameOrig"].fillna("C_UNKNOWN").astype(str)
    df["nameDest"] = df["nameDest"].astype(object)
    valid = df[~bad].copy()
    valid["step"] = valid["step"].astype(int)
    return valid, problems


# ------------------------------------------------------------------ scoring
def build_model_input(valid: pd.DataFrame, known_history: pd.DataFrame | None = None, manual_history: dict | None = None):
    """Features with the shared code. Destination history = the batch itself (earlier steps), optionally combined
    with known history (from the dataset) or a manually entered history for a single transaction."""
    rows = valid.copy()
    rows["nameDest"] = rows["nameDest"].where(rows["nameDest"].notna(), None)
    if manual_history is not None:
        h = pd.DataFrame({"dest_prior_txn_count": [manual_history.get("dest_prior_txn_count", np.nan)] * len(rows),
                          "dest_prior_amount_sum": [manual_history.get("dest_prior_txn_count", 0) * manual_history.get("dest_prior_amount_mean", 0)] * len(rows),
                          "dest_last_step": [rows["step"].iloc[0] - manual_history["dest_steps_since_last"]
                                             if pd.notna(manual_history.get("dest_steps_since_last")) else np.nan] * len(rows)},
                         index=rows.index)
        X = FE.build_features(rows, h)
        if manual_history.get("unknown"):
            X[FE.SEQUENCE_FEATURES] = np.nan       # unknown history → the pipeline's training-fitted median imputer
        return X
    named = rows["nameDest"].notna()
    hist = pd.DataFrame({"dest_prior_txn_count": 0.0, "dest_prior_amount_sum": 0.0, "dest_last_step": np.nan}, index=rows.index)
    if named.any():
        sub = rows[named]
        table = FE.destination_step_history(sub)
        if known_history is not None:
            table = table.merge(known_history, on=["nameDest", "step"], how="left", suffixes=("", "_known"))
            for c in FE.HISTORY_COLUMNS:
                table[c] = table[c + "_known"].combine_first(table[c])
            table = table[["nameDest", "step"] + FE.HISTORY_COLUMNS]
        hist.loc[sub.index] = FE.attach_history(sub, table).values
    return FE.build_features(rows, hist)


def score_transactions(valid: pd.DataFrame, art: dict, known_history=None, manual_history=None) -> pd.DataFrame:
    out = valid.copy()
    in_scope = out["type"].isin(FE.SCOPE_TYPES)
    out["risk_score"] = np.nan
    out["tier"] = "Out of scope"
    out["predicted_suspicious"] = 0
    if in_scope.any():
        X = build_model_input(out[in_scope], known_history, manual_history)
        s = art["pipe"].predict_proba(X)[:, 1]
        t = art["tiers"]
        out.loc[in_scope, "risk_score"] = s
        out.loc[in_scope, "tier"] = np.where(s >= t["high_threshold"], "High", np.where(s >= t["medium_threshold"], "Medium", "Low"))
        out.loc[in_scope, "predicted_suspicious"] = (s >= t["decision_threshold"]).astype(int)
    out["model_note"] = np.where(in_scope, "", "Not scored: no fraud of this type exists in the training data (PAYMENT/CASH_IN/DEBIT)")
    return out.sort_values("risk_score", ascending=False, na_position="last")


def explain_rows(valid_scored: pd.DataFrame, art: dict, known_history=None, manual_history=None, k: int = 5):
    """SHAP explanation per in-scope row: (shap_frame, transformed_features, reasons dict)."""
    rows = valid_scored[valid_scored["type"].isin(FE.SCOPE_TYPES)]
    if rows.empty:
        return None, None, {}
    X = build_model_input(rows, known_history, manual_history)
    ex = art["explainer"]
    Xt = ex.transform(X)
    sv = ex.shap_values(Xt, already_transformed=True)
    reasons = {idx: XAI.top_reasons(sv.loc[idx], Xt.loc[idx], rows.loc[idx].to_dict(), k=k) for idx in rows.index}
    return sv, Xt, reasons


def queue_row_features(art: dict, ref: str):
    """Rebuild a queue transaction's features from its raw fields + the stored destination history."""
    q = art["queue"]
    row = q[q.transaction_ref == ref]
    valid, problems = validate_transactions(row[REQUIRED + OPTIONAL])
    assert not problems, problems
    valid.index = row.index
    return valid, build_model_input(valid, art["qhist"])


# ------------------------------------------------------------------ review log
def load_reviews() -> pd.DataFrame:
    if REVIEW_LOG.exists():
        return pd.read_csv(REVIEW_LOG)
    return pd.DataFrame(columns=["timestamp", "transaction_ref", "status", "investigator", "note", "risk_score", "tier"])


def save_review(ref: str, status: str, investigator: str, note: str, risk_score=None, tier=None) -> pd.DataFrame:
    if status not in REVIEW_STATUSES:
        raise ValueError(f"Unknown status {status!r}")
    log = load_reviews()
    entry = {"timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "transaction_ref": ref, "status": status,
             "investigator": (investigator or "anonymous").strip()[:60], "note": (note or "").strip()[:2000],
             "risk_score": risk_score, "tier": tier}
    log = pd.concat([log, pd.DataFrame([entry])], ignore_index=True)
    log.to_csv(REVIEW_LOG, index=False)
    return log


def latest_status(log: pd.DataFrame) -> dict:
    if log.empty:
        return {}
    return log.sort_values("timestamp").groupby("transaction_ref")["status"].last().to_dict()
