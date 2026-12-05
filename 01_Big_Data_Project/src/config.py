"""Shared configuration for the Big Data Fraud Detection project.

Every script (PySpark pipeline and the pandas reference run) imports its
paths, constants and definitions from here, so that all components use the
same data definitions.
"""
from pathlib import Path

# ---------------------------------------------------------------- paths
ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "raw" / "PS_20174392719_1491204439457_log.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
CLEAN_PARQUET = PROCESSED_DIR / "transactions_clean.parquet"
EDA_DIR = PROCESSED_DIR / "eda"
# Power BI tables live in ONE shared folder of the integrated project (used by Power BI and the ML page too)
POWERBI_DIR = ROOT.parent / "04_Datasets_and_Artifacts" / "Dashboard_Data"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
FIG_DIR = REPORTS_DIR / "figures"
SQL_RESULTS_DIR = REPORTS_DIR / "spark_sql_results"

# ---------------------------------------------------------------- dataset facts
EXPECTED_ROWS = 6_362_620
ORIGINAL_COLUMNS = [
    "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
    "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud",
]
TRANSACTION_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]
# Verified from the data: fraud occurs only in these two types.
FRAUD_PRONE_TYPES = ["TRANSFER", "CASH_OUT"]

# Amount buckets (lower bound inclusive, upper bound exclusive)
AMOUNT_BUCKETS = [
    ("1. < 1K", 0, 1_000),
    ("2. 1K-10K", 1_000, 10_000),
    ("3. 10K-100K", 10_000, 100_000),
    ("4. 100K-1M", 100_000, 1_000_000),
    ("5. 1M-10M", 1_000_000, 10_000_000),
    ("6. >= 10M", 10_000_000, float("inf")),
]
LARGE_TRANSFER_THRESHOLD = 200_000  # PaySim's isFlaggedFraud rule threshold

# ---------------------------------------------------------------- ML setup
SEED = 42
# Deterministic split on the last digit of the numeric part of nameOrig.
# Identical in Spark and pandas, so both implementations use exactly the
# same rows. Digits 0-6 -> train (~70%), 7 -> validation (~10%), 8-9 -> test (~20%).
TRAIN_DIGITS = [0, 1, 2, 3, 4, 5, 6]
VALID_DIGITS = [7]
TEST_DIGITS = [8, 9]

# Features used by the models (identifiers and isFlaggedFraud excluded).
FULL_FEATURES = [
    "amount", "is_transfer", "hour_of_day",
    "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
    "orig_balance_diff", "dest_balance_diff",
    "error_balance_orig", "error_balance_dest",
    "orig_emptied", "dest_zero_both", "amount_to_orig_balance",
]
# Ablation set: no balance columns (Kaggle notes balances of fraud rows are
# affected by cancellation in the simulator, a potential leakage source).
NO_BALANCE_FEATURES = ["amount", "is_transfer", "hour_of_day"]

MODEL_NAMES = ["Logistic Regression", "Decision Tree", "Random Forest", "Gradient Boosting"]

# Suspicious-pattern rules (label -> Spark SQL boolean expression). The pandas
# reference implementation evaluates the same expressions with DataFrame.eval
# after replacing SQL keywords, so both use identical definitions.
SUSPICIOUS_PATTERNS = [
    ("P1 Whole origin balance moved (amount = oldbalanceOrg > 0)", "amount = oldbalanceOrg AND amount > 0"),
    ("P2 Origin account emptied (old > 0, new = 0)", "orig_emptied = 1"),
    ("P3 Customer destination shows no balance change", "dest_zero_both = 1 AND dest_type = 'C'"),
    ("P4 Origin balance error (|error| > 0.01)", "orig_error_flag = 1"),
    ("P5 TRANSFER above 200K", "type = 'TRANSFER' AND amount > 200000"),
    ("P6 Amount at simulator cap (= 10,000,000)", "amount = 10000000"),
    ("P7 P1 AND P3 combined", "amount = oldbalanceOrg AND amount > 0 AND dest_zero_both = 1 AND dest_type = 'C'"),
]
