"""UI smoke tests with a minimal Streamlit STAND-IN (no real browser, no real Streamlit runtime).

They execute app.py page by page with scripted widget values and check that pages render, that errors are shown
instead of crashes, and that review decisions persist. They do NOT prove the real Streamlit UI works: that is
covered by test_app_ui_real.py (skipped when Streamlit is not installed).
"""
import sys
import types

import pandas as pd
import pytest

import app_logic as AL

APP_PY = AL.APP_DIR / "app.py"


class _Ctx:
    def __init__(self, st): self._st = st
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, name): return getattr(self._st, name)


class StubStreamlit(types.ModuleType):
    """Returns configured widget values and records rendered elements."""
    def __init__(self, values):
        super().__init__("streamlit"); self.calls = []; self.values = values
        self.column_config = types.SimpleNamespace(ProgressColumn=lambda *a, **k: None)
        self.sidebar = self
    def _rec(self, kind, *a, **k): self.calls.append((kind, a[0] if a else None))
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: self._rec(name, *a, **k)
    def cache_resource(self, *a, **k): return (lambda f: f) if not (a and callable(a[0])) else a[0]
    def columns(self, spec, **k): return [_Ctx(self) for _ in range(spec if isinstance(spec, int) else len(spec))]
    def tabs(self, names): return [_Ctx(self) for _ in names]
    def form(self, *a, **k): return _Ctx(self)
    def expander(self, *a, **k): return _Ctx(self)
    def radio(self, label, options, index=0, **k): return self.values.get(label, list(options)[index])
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


class _Upload:
    def __init__(self, data: bytes): self._d = data
    def getvalue(self): return self._d


def run_page(monkeypatch, page, values):
    st = StubStreamlit({"Go to": page, **values})
    monkeypatch.setitem(sys.modules, "streamlit", st)
    exec(compile(APP_PY.read_text(encoding="utf-8"), "app.py", "exec"), {"__name__": "__main__", "__file__": str(APP_PY)})
    return st.calls, [c for c in st.calls if c[0] == "error"]


GOOD_CSV = pd.DataFrame([
    {"step": 5, "type": "TRANSFER", "amount": 5000, "oldbalanceOrg": 5000, "newbalanceOrig": 0, "oldbalanceDest": 0, "newbalanceDest": 0, "nameDest": "C9"},
    {"step": 6, "type": "PAYMENT", "amount": 5, "oldbalanceOrg": 9, "newbalanceOrig": 4, "oldbalanceDest": 0, "newbalanceDest": 0, "nameDest": "M9"},
]).to_csv(index=False).encode()
PRIOR_CSV = b"nameDest,prior_txn_count,prior_amount_sum,last_step\nC9,3,9000,2\n"

SCENARIOS = [
    ("Overview renders", "🏠 Overview", {}, False),
    ("Score: single transaction (new destination)", "🔎 Score New Transactions", {"Score and explain": True}, False),
    ("Score: valid CSV, unknown history (default)", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(GOOD_CSV)}, False),
    ("Score: valid CSV, history from file only", "🔎 Score New Transactions", {"History source": "batch", "Upload transactions (CSV)": _Upload(GOOD_CSV)}, False),
    ("Score: valid CSV + prior-history file", "🔎 Score New Transactions",
     {"History source": "batch+prior", "Prior-history summary (CSV): " + ", ".join(AL.PRIOR_HISTORY_COLUMNS): _Upload(PRIOR_CSV),
      "Upload transactions (CSV)": _Upload(GOOD_CSV)}, False),
    ("Score: invalid CSV → friendly error", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(b"step,type,amount\n1,TRANSFER,-5\n")}, True),
    ("Score: malformed file → friendly error", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(b"\x00\xff\x00garbage")}, True),
    ("Score: empty file → friendly error", "🔎 Score New Transactions", {"Upload transactions (CSV)": _Upload(b"")}, True),
    ("Model & Explainability renders", "📊 Model & Explainability", {}, False),
]


@pytest.mark.parametrize("name,page,values,expect_error", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_page_renders(monkeypatch, name, page, values, expect_error):
    calls, errors = run_page(monkeypatch, page, values)
    assert bool(errors) == expect_error, f"errors: {errors}"
    assert any(c[0] in ("title", "dataframe", "metric") for c in calls)


def test_queue_page_explains_and_saves_decision(monkeypatch, art):
    ref = art["queue"].transaction_ref.iloc[0]
    calls, errors = run_page(monkeypatch, "📋 Investigation Queue",
                             {"Open a transaction for review": ref, "💾 Save decision": True, "Status": "Escalated",
                              "Investigator": "smoke-test", "toggle": True})
    assert not errors
    log = AL.load_reviews()
    assert (log.investigator == "smoke-test").any() and (log.status == "Escalated").any()
    calls, errors = run_page(monkeypatch, "📝 Review Log", {})
    assert not errors and any(c[0] == "download_button" for c in calls)
