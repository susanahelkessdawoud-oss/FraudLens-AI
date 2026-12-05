"""UI tests with the REAL Streamlit runtime (streamlit.testing.v1.AppTest).

Skipped automatically when Streamlit is not installed. Install the pinned requirements and run:
    python -m pytest 03_Integrated_System/Streamlit_App/tests/test_app_ui_real.py -v
"""
import pytest

st_testing = pytest.importorskip("streamlit.testing.v1", reason="Streamlit is not installed")

import app_logic as AL  # noqa: E402

APP_PY = str(AL.APP_DIR / "app.py")


def _app():
    at = st_testing.AppTest.from_file(APP_PY, default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def _go(at, page):
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, at.exception
    return at


def test_overview_shows_branding_and_disclaimer():
    at = _app()
    assert any("FraudLens AI" in t.value for t in at.title)
    assert any("not 'confirmed fraud'" in w.value for w in at.warning)


def test_queue_review_decision_is_saved():
    at = _go(_app(), "📋 Investigation Queue")
    assert at.dataframe, "queue table not rendered"
    at.selectbox[-1].set_value("Escalated")
    at.text_input[0].set_value("real-streamlit-test")
    at.text_area[0].set_value("account drained to a first-contact destination")
    at.button[-1].click().run()
    assert not at.exception, at.exception
    assert any("Saved" in s.value for s in at.success)
    assert (AL.load_reviews().investigator == "real-streamlit-test").any()


def test_single_transaction_is_scored_and_explained():
    at = _go(_app(), "🔎 Score New Transactions")
    at.button[0].click().run()     # "Score and explain" with the form defaults
    assert not at.exception, at.exception
    assert any("Scored 1" in s.value for s in at.success)


def test_model_page_and_review_log_render():
    for page in ["📊 Model & Explainability", "📝 Review Log"]:
        _go(_app(), page)
