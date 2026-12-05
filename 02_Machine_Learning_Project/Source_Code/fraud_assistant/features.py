"""Shared feature definitions: the single source of truth for training, the Streamlit app and Power BI.

The Big Data Spark notebook implements the same definitions with Window functions
(see 03_Integrated_System/Shared_Data_Contracts/feature_schema.md); a consistency
check compares both.

Leakage rules
* No label-derived information (isFraud, isFlaggedFraud) is ever used as a feature.
* Account identifiers are never features. nameDest is only used to compute the
  destination's *history* (what the system had already seen in EARLIER steps).
* Same-step transactions are excluded from history because their order inside a
  step is unknown in PaySim.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

RAW_COLUMNS = ["step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
               "nameDest", "oldbalanceDest", "newbalanceDest"]
LABEL = "isFraud"
SCOPE_TYPES = ["TRANSFER", "CASH_OUT"]          # the only types that contain fraud (verified in EDA)
ALL_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]

BASE_FEATURES = [  # identical to the Big Data / MLlib feature set
    "amount", "is_transfer", "hour_of_day", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest",
    "newbalanceDest", "orig_balance_diff", "dest_balance_diff", "error_balance_orig", "error_balance_dest",
    "orig_emptied", "dest_zero_both", "amount_to_orig_balance"]
SEQUENCE_FEATURES = [  # NEW: destination behaviour from earlier steps
    "dest_prior_txn_count", "dest_is_new", "dest_steps_since_last", "dest_prior_amount_mean",
    "amount_to_dest_prior_mean"]
NO_HISTORY_STEPS = 9999.0    # sentinel for "destination never seen before"
FEATURES = BASE_FEATURES + SEQUENCE_FEATURES   # + 'amount_type_zscore' added inside the model pipeline

FEATURE_DESCRIPTIONS = {
    "amount": "Transaction amount",
    "is_transfer": "1 = TRANSFER, 0 = CASH_OUT",
    "hour_of_day": "(step - 1) mod 24, simulated hour of the day",
    "oldbalanceOrg": "Origin balance before the transaction",
    "newbalanceOrig": "Origin balance after the transaction",
    "oldbalanceDest": "Destination balance before the transaction",
    "newbalanceDest": "Destination balance after the transaction",
    "orig_balance_diff": "oldbalanceOrg - newbalanceOrig (money that left the origin)",
    "dest_balance_diff": "newbalanceDest - oldbalanceDest (money that reached the destination)",
    "error_balance_orig": "newbalanceOrig + amount - oldbalanceOrg (0 when the origin balances explain the amount)",
    "error_balance_dest": "oldbalanceDest + amount - newbalanceDest",
    "orig_emptied": "1 if the origin had money and was left at 0",
    "dest_zero_both": "1 if the destination balance stayed 0 before and after although amount > 0",
    "amount_to_orig_balance": "amount / (oldbalanceOrg + 1); about 1 when the whole balance is moved",
    "dest_prior_txn_count": "Transactions the destination received in EARLIER steps",
    "dest_is_new": "1 if the destination had never received a transaction before",
    "dest_steps_since_last": f"Steps since the destination last received money ({NO_HISTORY_STEPS:.0f} = never)",
    "dest_prior_amount_mean": "Mean amount the destination received in earlier steps (0 = never)",
    "amount_to_dest_prior_mean": "amount / (dest_prior_amount_mean + 1): size vs the destination's usual inflow",
    "amount_type_zscore": "Z-score of log(amount) within its type, learned on the training data (amount anomaly)",
}


HISTORY_COLUMNS = ["dest_prior_txn_count", "dest_prior_amount_sum", "dest_last_step"]


def destination_step_history(df: pd.DataFrame) -> pd.DataFrame:
    """History table keyed by (nameDest, step): what the system had seen for that destination in
    EARLIER steps. Uses ALL transaction types, never labels. The Spark notebook produces the identical
    table with Window functions (dest_step_history.parquet), so either source can be used."""
    g = (df.groupby(["nameDest", "step"], sort=True, observed=True)
           .agg(n=("amount", "size"), s=("amount", "sum")).reset_index())
    grp = g.groupby("nameDest", sort=False, observed=True)
    g["dest_prior_txn_count"] = grp["n"].cumsum() - g["n"]
    g["dest_prior_amount_sum"] = grp["s"].cumsum() - g["s"]
    g["dest_last_step"] = grp["step"].shift(1)
    return g[["nameDest", "step"] + HISTORY_COLUMNS]


def attach_history(df: pd.DataFrame, history_table: pd.DataFrame) -> pd.DataFrame:
    """Looks up (nameDest, step) in the history table; returns HISTORY_COLUMNS aligned with df.index.
    Unknown destinations get no history (count 0, never seen)."""
    m = df[["nameDest", "step"]].merge(history_table, on=["nameDest", "step"], how="left")
    m.index = df.index
    return m[HISTORY_COLUMNS]


def destination_history(df: pd.DataFrame) -> pd.DataFrame:
    """Convenience: history computed from the rows of df themselves (full dataset or an uploaded batch)."""
    return attach_history(df, destination_step_history(df))


def build_features(df: pd.DataFrame, history: pd.DataFrame | None = None) -> pd.DataFrame:
    """Row-level + sequence features. `history` (optional) supplies precomputed destination history
    columns (dest_prior_txn_count, dest_prior_amount_sum, dest_last_step); otherwise it is computed
    from the rows in `df` themselves (fine for a full dataset or for an uploaded batch)."""
    x = pd.DataFrame(index=df.index)
    amount = df["amount"].astype(float)
    x["amount"] = amount
    x["is_transfer"] = (df["type"] == "TRANSFER").astype("int8")
    x["hour_of_day"] = ((df["step"].astype(int) - 1) % 24).astype("int8")
    for c in ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
        x[c] = df[c].astype(float)
    x["orig_balance_diff"] = x.oldbalanceOrg - x.newbalanceOrig
    x["dest_balance_diff"] = x.newbalanceDest - x.oldbalanceDest
    x["error_balance_orig"] = x.newbalanceOrig + amount - x.oldbalanceOrg
    x["error_balance_dest"] = x.oldbalanceDest + amount - x.newbalanceDest
    x["orig_emptied"] = ((x.oldbalanceOrg > 0) & (x.newbalanceOrig == 0)).astype("int8")
    x["dest_zero_both"] = ((x.oldbalanceDest == 0) & (x.newbalanceDest == 0) & (amount > 0)).astype("int8")
    x["amount_to_orig_balance"] = amount / (x.oldbalanceOrg + 1.0)

    h = history if history is not None else destination_history(df)
    cnt = h["dest_prior_txn_count"].fillna(0).astype(float)
    x["dest_prior_txn_count"] = cnt
    x["dest_is_new"] = (cnt == 0).astype("int8")
    last = h["dest_last_step"]
    x["dest_steps_since_last"] = np.where(last.isna(), NO_HISTORY_STEPS, df["step"].astype(float) - last)
    mean_prior = np.where(cnt > 0, h["dest_prior_amount_sum"].fillna(0) / cnt.replace(0, 1), 0.0)
    x["dest_prior_amount_mean"] = mean_prior
    x["amount_to_dest_prior_mean"] = amount / (mean_prior + 1.0)
    return x[FEATURES]


def split_digit(name_orig: pd.Series) -> pd.Series:
    """Deterministic split key shared with the Big Data / MLlib pipeline (last digit of nameOrig)."""
    return (name_orig.str[1:].astype("int64") % 10).astype("int8")


def split_label(digit: pd.Series) -> pd.Series:
    return pd.Series(np.where(digit <= 6, "train", np.where(digit == 7, "validation", "test")), index=digit.index)
