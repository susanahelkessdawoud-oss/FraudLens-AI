"""Logic tests for the FraudLens AI app (no Streamlit needed).

Covers: artifact/schema consistency, notebook ↔ app score equality, SHAP local accuracy, input validation
(required fields, types, ranges, missing values, unknown categories, empty and malformed files), explicit
destination-history modes for uploads, tier consistency and the review log.

Run:  python -m pytest 03_Integrated_System/Streamlit_App/tests -q
"""
import json

import numpy as np
import pandas as pd
import pytest

import app_logic as AL


def _valid(frame):
    valid, problems = AL.validate_transactions(frame)
    assert not problems, problems
    return valid


# ------------------------------------------------------------------ artifacts and consistency
def test_artifacts_load_and_schema_matches(art):
    assert art["schema"]["model_features"] == AL.FE.FEATURES
    assert len(AL.FE.FEATURES) == 19 and art["schema"]["pipeline_adds"] == ["amount_type_zscore"]
    assert set(art["pipe"].named_steps) >= {"amount_zscore", "impute", "model"}


def test_no_label_or_id_in_features():
    banned = {"isFraud", "isFlaggedFraud", "nameOrig", "nameDest", "step"}
    assert not banned & set(AL.FE.FEATURES)


def test_saved_model_sklearn_version_matches_installed(art):
    import sklearn
    assert art["card"]["sklearn_version"] == sklearn.__version__, (
        f"model saved with scikit-learn {art['card']['sklearn_version']}, installed {sklearn.__version__}: "
        "install the pinned version from requirements.txt")


def test_all_queue_scores_equal_notebook_scores(art, queue):
    valid = _valid(queue[AL.REQUIRED + AL.OPTIONAL]); valid.index = queue.index
    scored = AL.score_transactions(valid, art, known_history=art["qhist"])
    diff = np.abs(scored.loc[queue.index, "risk_score"].values - queue.risk_score.values).max()
    assert diff < 1e-9, f"max score difference {diff}"
    assert (scored.loc[queue.index, "tier"].values == queue.tier.values).all()


def test_tiers_follow_risk_tiers_json(art):
    t = art["tiers"]
    names = AL.tier_names(t)
    assert names[0] == "High" and names[-1] == "Low"
    if not t.get("medium_used", True):
        assert "Medium" not in names and t["medium_threshold"] is None
    s = np.array([0.0, t["decision_threshold"] - 1e-9, t["high_threshold"], 1.0])
    out = AL.assign_tiers(s, t)
    assert out[-1] == "High" and out[2] == "High" and out[0] == "Low"
    assert set(out) <= set(names)


def test_shap_local_accuracy(art, queue):
    sample = queue.head(30)
    valid = _valid(sample[AL.REQUIRED + AL.OPTIONAL]); valid.index = sample.index
    sv, Xt, reasons = AL.explain_rows(valid, art, known_history=art["qhist"])
    out = art["explainer"].model_output(Xt)
    assert np.abs(sv.sum(axis=1).values + art["explainer"].expected_value - out).max() < 1e-8
    assert all(len(r) == 5 and r[0]["reason"] for r in reasons.values())


# ------------------------------------------------------------------ validation
ROW = {"step": 1, "type": "TRANSFER", "amount": 5, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}
INVALID = {
    "missing column": pd.DataFrame([{"step": 1, "type": "TRANSFER", "amount": 5.0}]),
    "negative amount": pd.DataFrame([{**ROW, "amount": -5}]),
    "non-numeric": pd.DataFrame([{**ROW, "amount": "abc"}]),
    "missing value": pd.DataFrame([{**ROW, "amount": None}]),
    "unknown category": pd.DataFrame([{**ROW, "type": "CRYPTO"}]),
    "step out of range": pd.DataFrame([{**ROW, "step": 0}]),
    "implausible value": pd.DataFrame([{**ROW, "amount": 1e15}]),
    "empty": pd.DataFrame(),
}


@pytest.mark.parametrize("name", list(INVALID))
def test_invalid_input_rejected_with_friendly_message(name):
    valid, problems = AL.validate_transactions(INVALID[name])
    assert len(valid) == 0 and problems
    assert all(isinstance(p["message"], str) and p["message"] for p in problems)


@pytest.mark.parametrize("data,expected", [
    (b"", "empty"), (b"   \n", "empty"),
    (b"step,type,amount,oldbalanceOrg,newbalanceOrig,oldbalanceDest,newbalanceDest\n", "no transactions"),
    (b"\xff\xfe\x00g\x00a\x00r", "UTF-8"),
    (b'step,type\n1,"TRANSFER\n', "could not be read"),
])
def test_uploaded_file_problems_are_friendly(data, expected):
    df, problems = AL.read_uploaded_csv(data)
    assert df is None and problems and expected.lower() in problems[0]["message"].lower()


def test_upload_row_limit(monkeypatch):
    monkeypatch.setattr(AL, "MAX_UPLOAD_ROWS", 2)
    df, problems = AL.read_uploaded_csv(b"step,type\n1,TRANSFER\n2,TRANSFER\n3,TRANSFER\n")
    assert df is None and "at most" in problems[0]["message"]


def test_mixed_batch_scores_valid_rows_and_reports_invalid(art):
    frame = pd.DataFrame([
        {**ROW, "step": 10, "type": "transfer ", "amount": 1000, "oldbalanceOrg": 1000, "nameDest": "C1"},
        {**ROW, "step": 11, "type": "CASH_OUT", "amount": 1000, "oldbalanceOrg": 1000, "newbalanceDest": 1000, "nameDest": "C1"},
        {**ROW, "step": 12, "type": "PAYMENT", "amount": 10, "oldbalanceOrg": 50, "newbalanceOrig": 40, "nameDest": "M1"},
        {**ROW, "step": 12, "type": "TRANSFER", "amount": -1}])
    valid, problems = AL.validate_transactions(frame)
    assert len(valid) == 3 and len(problems) == 1 and problems[0]["row"] == 4
    scored = AL.score_transactions(valid, art)
    assert scored.loc[2, "tier"] == "Out of scope" and np.isnan(scored.loc[2, "risk_score"])
    assert "no fraud examples" in scored.loc[2, "model_note"]
    assert scored.risk_score.notna().sum() == 2


# ------------------------------------------------------------------ destination history (sequence features)
def _batch():
    return _valid(pd.DataFrame([
        {**ROW, "step": 10, "amount": 1000, "oldbalanceOrg": 1000, "nameDest": "C1"},
        {**ROW, "step": 10, "type": "CASH_OUT", "amount": 50, "oldbalanceOrg": 900, "newbalanceOrig": 850, "nameDest": "C1"},
        {**ROW, "step": 11, "type": "PAYMENT", "amount": 70, "oldbalanceOrg": 900, "newbalanceOrig": 830, "nameDest": "C1"},
        {**ROW, "step": 12, "type": "CASH_OUT", "amount": 1000, "oldbalanceOrg": 1000, "newbalanceDest": 1000, "nameDest": "C1"}]))


def test_batch_history_uses_earlier_steps_only_and_all_types(art):
    X = AL.build_model_input(_batch())
    assert X.loc[0, "dest_is_new"] == 1 and X.loc[1, "dest_is_new"] == 1          # same step: order unknown → not history
    assert X.loc[3, "dest_prior_txn_count"] == 3                                    # steps 10, 10, 11 (incl. PAYMENT)
    assert X.loc[3, "dest_steps_since_last"] == 1


def test_history_mode_is_visible_in_scored_output(art):
    b = _batch()
    assert set(AL.score_transactions(b, art).history_source.replace("", np.nan).dropna()) == {AL.HISTORY_NOTES["batch"]}
    unk = AL.score_transactions(b, art, manual_history={"unknown": True})
    assert set(unk.history_source.replace("", np.nan).dropna()) == {AL.HISTORY_NOTES["unknown"]}


def test_unknown_history_sets_sequence_features_missing(art):
    X = AL.build_model_input(_batch(), manual_history={"unknown": True})
    assert X[AL.FE.SEQUENCE_FEATURES].isna().all().all()


def test_prior_history_is_added_to_batch_history(art):
    prior, problems = AL.validate_prior_history(pd.DataFrame([{"nameDest": "C1", "prior_txn_count": "4", "prior_amount_sum": "4000", "last_step": "2"}]))
    assert not problems
    X = AL.build_model_input(_batch(), prior_history=prior)
    assert X.loc[0, "dest_prior_txn_count"] == 4 and X.loc[0, "dest_is_new"] == 0 and X.loc[0, "dest_steps_since_last"] == 8
    assert X.loc[3, "dest_prior_txn_count"] == 7 and X.loc[3, "dest_steps_since_last"] == 1


@pytest.mark.parametrize("frame,msg", [
    (pd.DataFrame([{"nameDest": "C1"}]), "missing column"),
    (pd.DataFrame([{"nameDest": "C1", "prior_txn_count": "x", "prior_amount_sum": 1, "last_step": 1}]), "must be a number"),
    (pd.DataFrame([{"nameDest": "C1", "prior_txn_count": -1, "prior_amount_sum": 1, "last_step": 1}]), "negative"),
    (pd.DataFrame([{"nameDest": "C1", "prior_txn_count": 1, "prior_amount_sum": 1, "last_step": 1}] * 2), "only once"),
])
def test_prior_history_validation(frame, msg):
    out, problems = AL.validate_prior_history(frame)
    assert out is None and any(msg in p["message"] for p in problems)


def test_explanations_use_same_history_as_scoring(art):
    b = _batch()
    scored = AL.score_transactions(b, art)
    sv, Xt, _ = AL.explain_rows(scored.loc[[3]], art, context=b)
    out = art["explainer"].model_output(Xt)
    logit = np.log(scored.loc[3, "risk_score"] / (1 - scored.loc[3, "risk_score"]))
    assert abs(out[0] - logit) < 1e-6, "explanation must be computed on the same features that were scored"


def test_manual_single_transaction_history_modes(art):
    valid = _valid(pd.DataFrame([{"step": 210, "type": "TRANSFER", "amount": 181000, "oldbalanceOrg": 181000, "newbalanceOrig": 0,
                                  "oldbalanceDest": 0, "newbalanceDest": 0, "nameOrig": "C_M", "nameDest": "C_MD"}]))
    for manual in [{"dest_prior_txn_count": 0, "dest_prior_amount_mean": 0, "dest_steps_since_last": None},
                   {"dest_prior_txn_count": 5, "dest_prior_amount_mean": 150000, "dest_steps_since_last": 24},
                   {"unknown": True}]:
        s = AL.score_transactions(valid, art, manual_history=manual)
        assert 0 <= s.risk_score.iloc[0] <= 1
        sv, Xt, _ = AL.explain_rows(s, art, manual_history=manual)
        assert sv is not None and np.isfinite(sv.values).all()


# ------------------------------------------------------------------ review log
def test_review_log_persistence(queue, temp_review_log):
    ref = queue.transaction_ref.iloc[0]
    AL.save_review(ref, "Under review", "tester", "first look", 0.99, "High")
    AL.save_review(ref, "Escalated", "tester", "account drained to a new destination", 0.99, "High")
    log = AL.load_reviews()
    assert temp_review_log.exists() and len(log) == 2 and AL.latest_status(log)[ref] == "Escalated"
    with pytest.raises(ValueError):
        AL.save_review(ref, "Deleted", "x", "")


def test_demo_input_files_behave_as_documented(art):
    root = AL.ROOT / "05_Documentation_and_Demo" / "Demo_Inputs"
    good, p1 = AL.read_uploaded_csv((root / "new_transactions_valid.csv").read_bytes())
    assert not p1 and not AL.validate_transactions(good)[1]
    bad, p2 = AL.read_uploaded_csv((root / "new_transactions_invalid.csv").read_bytes())
    valid, problems = AL.validate_transactions(bad)
    assert len(valid) == 1 and len(problems) == 5
