"""Tests for the Investigation Assistant.

1. Logic tests (app_logic): validation of valid/invalid inputs, identical feature schema, scoring
   consistency with the ML notebook, SHAP local accuracy, review log.
2. UI smoke test: executes app.py page by page with a minimal stand-in for the `streamlit` module
   (used only where Streamlit itself is not installed), with valid, invalid and malformed inputs.

Run: python 03_Integrated_System/Streamlit_App/tests/test_app.py
"""
import io, json, os, sys, types, traceback
from pathlib import Path

import numpy as np
import pandas as pd

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
import app_logic as AL  # noqa: E402

RESULTS = []


def case(name):
    def deco(fn):
        try:
            fn(); RESULTS.append((name, "PASS", ""))
        except Exception as e:
            RESULTS.append((name, "FAIL", f"{type(e).__name__}: {e}")); traceback.print_exc()
        return fn
    return deco


ART = AL.load_artifacts()
Q = ART["queue"]


@case("artifacts load; app feature schema == saved model schema")
def _():
    assert ART["schema"]["model_features"] == AL.FE.FEATURES
    assert set(ART["pipe"].named_steps) >= {"amount_zscore", "impute", "model"}


@case("queue scores recomputed by the app == scores saved by the ML notebook (same pipeline + features)")
def _():
    sample = Q.sample(400, random_state=1)
    valid, problems = AL.validate_transactions(sample[AL.REQUIRED + AL.OPTIONAL])
    assert not problems, problems[:3]
    valid.index = sample.index
    scored = AL.score_transactions(valid, ART, known_history=ART["qhist"])
    diff = np.abs(scored.loc[sample.index, "risk_score"].values - sample.risk_score.values).max()
    assert diff < 1e-9, f"max score difference {diff}"
    assert (scored.loc[sample.index, "tier"].values == sample.tier.values).all()


@case("SHAP local accuracy in the app: base + sum(SHAP) == model output")
def _():
    sample = Q.head(30)
    valid, _ = AL.validate_transactions(sample[AL.REQUIRED + AL.OPTIONAL]); valid.index = sample.index
    sv, Xt, reasons = AL.explain_rows(valid, ART, known_history=ART["qhist"])
    out = ART["explainer"].model_output(Xt)
    assert np.abs(sv.sum(axis=1).values + ART["explainer"].expected_value - out).max() < 1e-8
    assert all(len(r) == 5 and r[0]["reason"] for r in reasons.values())


CASES_INVALID = {
    "missing column": pd.DataFrame([{"step": 1, "type": "TRANSFER", "amount": 5.0}]),
    "negative amount": pd.DataFrame([{"step": 1, "type": "TRANSFER", "amount": -5, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "non-numeric": pd.DataFrame([{"step": 1, "type": "TRANSFER", "amount": "abc", "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "missing value": pd.DataFrame([{"step": 1, "type": "TRANSFER", "amount": None, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "unknown category": pd.DataFrame([{"step": 1, "type": "CRYPTO", "amount": 5, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "step out of range": pd.DataFrame([{"step": 0, "type": "TRANSFER", "amount": 5, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "implausible value": pd.DataFrame([{"step": 3, "type": "TRANSFER", "amount": 1e15, "oldbalanceOrg": 1, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0}]),
    "empty": pd.DataFrame(),
}
for name, frame in CASES_INVALID.items():
    @case(f"invalid input rejected with a friendly message: {name}")
    def _(frame=frame):
        valid, problems = AL.validate_transactions(frame)
        assert len(valid) == 0 and problems and all(isinstance(p["message"], str) and p["message"] for p in problems)


@case("mixed batch: invalid rows reported, valid rows still scored, out-of-scope type handled")
def _():
    frame = pd.DataFrame([
        {"step": 10, "type": "transfer ", "amount": 1000, "oldbalanceOrg": 1000, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0, "nameDest": "C1"},
        {"step": 11, "type": "CASH_OUT", "amount": 1000, "oldbalanceOrg": 1000, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 1000, "nameDest": "C1"},
        {"step": 12, "type": "PAYMENT", "amount": 10, "oldbalanceOrg": 50, "newbalanceOrig": 40, "oldbalanceDest": 0, "newbalanceDest": 0, "nameDest": "M1"},
        {"step": 12, "type": "TRANSFER", "amount": -1, "oldbalanceOrg": 50, "newbalanceOrig": 40, "oldbalanceDest": 0, "newbalanceDest": 0}])
    valid, problems = AL.validate_transactions(frame)
    assert len(valid) == 3 and len(problems) == 1 and problems[0]["row"] == 4
    scored = AL.score_transactions(valid, ART)
    assert scored.loc[2, "tier"] == "Out of scope" and np.isnan(scored.loc[2, "risk_score"])
    assert scored.risk_score.notna().sum() == 2
    X = AL.build_model_input(valid[valid.type.isin(["TRANSFER", "CASH_OUT"])])
    assert X.loc[0, "dest_is_new"] == 1 and X.loc[1, "dest_prior_txn_count"] == 1      # sequence within the batch


@case("manual single transaction: new / known / unknown destination history all score")
def _():
    frame = pd.DataFrame([{"step": 210, "type": "TRANSFER", "amount": 181000, "oldbalanceOrg": 181000, "newbalanceOrig": 0,
                           "oldbalanceDest": 0, "newbalanceDest": 0, "nameOrig": "C_M", "nameDest": "C_MD"}])
    valid, problems = AL.validate_transactions(frame); assert not problems
    for manual in [{"dest_prior_txn_count": 0, "dest_prior_amount_mean": 0, "dest_steps_since_last": None},
                   {"dest_prior_txn_count": 5, "dest_prior_amount_mean": 150000, "dest_steps_since_last": 24},
                   {"unknown": True}]:
        s = AL.score_transactions(valid, ART, manual_history=manual)
        assert 0 <= s.risk_score.iloc[0] <= 1
        sv, Xt, _ = AL.explain_rows(s, ART, manual_history=manual)
        assert sv is not None and np.isfinite(sv.values).all()


@case("review log: save, reload, latest status, unknown status rejected")
def _():
    if AL.REVIEW_LOG.exists(): AL.REVIEW_LOG.unlink()
    ref = Q.transaction_ref.iloc[0]
    AL.save_review(ref, "Under review", "tester", "first look", 0.99, "High")
    AL.save_review(ref, "Escalated", "tester", "confirmed pattern of account draining", 0.99, "High")
    log = AL.load_reviews()
    assert len(log) == 2 and AL.latest_status(log)[ref] == "Escalated"
    try:
        AL.save_review(ref, "Deleted", "x", "")
        raise AssertionError("invalid status accepted")
    except ValueError:
        pass
    AL.REVIEW_LOG.unlink()


# ------------------------------------------------------------------ UI smoke test with a Streamlit stand-in
class _Ctx:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, name): return getattr(ST, name)


class StubStreamlit(types.ModuleType):
    """Minimal stand-in: returns configured widget values, records rendered elements."""
    def __init__(self):
        super().__init__("streamlit"); self.calls = []; self.values = {}
        self.column_config = types.SimpleNamespace(ProgressColumn=lambda *a, **k: None)
        self.sidebar = self
    def _rec(self, kind, *a, **k): self.calls.append((kind, a[0] if a else None)); return None
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: self._rec(name, *a, **k)
    def cache_resource(self, *a, **k):
        return (lambda f: f) if not (a and callable(a[0])) else a[0]
    def columns(self, spec, **k): return [_Ctx() for _ in range(spec if isinstance(spec, int) else len(spec))]
    def tabs(self, names): return [_Ctx() for _ in names]
    def form(self, *a, **k): return _Ctx()
    def expander(self, *a, **k): return _Ctx()
    def radio(self, label, options, **k): return self.values.get(label, options[0])
    def selectbox(self, label, options, index=0, **k): return self.values.get(label, list(options)[index] if options else None)
    def multiselect(self, label, options, default=None, **k): return self.values.get(label, default or [])
    def slider(self, label, a, b, v, *x, **k): return self.values.get(label, v)
    def number_input(self, label, **k): return self.values.get(label, k.get("value"))
    def text_input(self, label, value="", **k): return self.values.get(label, value)
    def text_area(self, label, **k): return self.values.get(label, "")
    def toggle(self, label, **k): return self.values.get("toggle", False)
    def form_submit_button(self, label, **k): return self.values.get(label, False)
    def file_uploader(self, label, **k): return self.values.get(label)
    def stop(self): raise SystemExit("st.stop")


ST = StubStreamlit()
REAL_STREAMLIT = True
try:
    import streamlit  # noqa: F401
except ImportError:
    REAL_STREAMLIT = False
    sys.modules["streamlit"] = ST


def run_page(page, values):
    ST.values = {"Go to": page, **values}; ST.calls.clear()
    src = (APP / "app.py").read_text()
    exec(compile(src, "app.py", "exec"), {"__name__": "__main__", "__file__": str(APP / "app.py")})
    errors = [c for c in ST.calls if c[0] == "error"]
    return ST.calls, errors


class _Upload:
    def __init__(self, data: bytes): self._d = data
    def getvalue(self): return self._d


if not REAL_STREAMLIT:
    ref0 = Q.transaction_ref.iloc[0]
    good_csv = pd.DataFrame([{"step": 5, "type": "TRANSFER", "amount": 5000, "oldbalanceOrg": 5000, "newbalanceOrig": 0, "oldbalanceDest": 0,
                              "newbalanceDest": 0, "nameDest": "C9"}, {"step": 6, "type": "PAYMENT", "amount": 5, "oldbalanceOrg": 9, "newbalanceOrig": 4,
                              "oldbalanceDest": 0, "newbalanceDest": 0, "nameDest": "M9"}]).to_csv(index=False).encode()
    bad_csv = b"step,type,amount\n1,TRANSFER,-5\n"
    scenarios = [
        ("page Overview renders", "🏠 Overview", {}, 0),
        ("page Queue renders + explains + saves a decision", "📋 Investigation Queue",
         {"Open a transaction for review": ref0, "💾 Save decision": True, "Status": "Escalated", "Investigator": "smoke-test",
          "toggle": True}, 0),
        ("page Score: single transaction (new destination)", "🔎 Score New Transactions", {"Score and explain": True}, 0),
        ("page Score: valid CSV upload", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(good_csv)}, 0),
        ("page Score: invalid CSV → friendly error, no crash", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(bad_csv)}, 1),
        ("page Score: malformed file → friendly error, no crash", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(b"\x00\xff\x00garbage")}, 1),
        ("page Model & Explainability renders", "📊 Model & Explainability", {}, 0),
        ("page Review Log shows the saved decision", "📝 Review Log", {}, 0),
    ]
    if AL.REVIEW_LOG.exists(): AL.REVIEW_LOG.unlink()
    for name, page, vals, expected_errors in scenarios:
        @case(f"UI smoke: {name}")
        def _(page=page, vals=vals, expected_errors=expected_errors):
            calls, errors = run_page(page, vals)
            assert (len(errors) >= 1) if expected_errors else (len(errors) == 0), f"errors: {errors}"
            assert any(c[0] in ("title", "dataframe", "metric") for c in calls)
    @case("UI smoke: review decision persisted by the Queue page")
    def _():
        log = AL.load_reviews(); assert (log.investigator == "smoke-test").any() and (log.status == "Escalated").any()
    if AL.REVIEW_LOG.exists(): AL.REVIEW_LOG.unlink()

print("\n================ APP TEST SUMMARY ================")
for n, s, m in RESULTS:
    print(f"{s:4}  {n}" + (f"   → {m}" if m else ""))
print(f"{sum(s == 'PASS' for _, s, _ in RESULTS)}/{len(RESULTS)} passed"
      + ("" if REAL_STREAMLIT else "  (UI layer exercised with a Streamlit stand-in: real Streamlit not installed here)"))
sys.exit(0 if all(s == "PASS" for _, s, _ in RESULTS) else 1)
