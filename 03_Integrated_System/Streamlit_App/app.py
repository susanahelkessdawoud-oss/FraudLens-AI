"""FraudLens AI: Explainable Mobile-Money Fraud Investigation Assistant (Streamlit app).

Run from the project root:   streamlit run 03_Integrated_System/Streamlit_App/app.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

import app_logic as AL

st.set_page_config(page_title="FraudLens AI · Fraud Investigation Assistant", page_icon="🔎", layout="wide")
ORANGE, BLUE = "#f47230", "#257de0"
TIER_ICON = {"High": "🔴 High", "Medium": "🟠 Medium", "Low": "🟢 Low", "Out of scope": "⚪ Out of scope"}


@st.cache_resource(show_spinner="Loading the saved model pipeline …")
def artifacts():
    return AL.load_artifacts()


def shap_chart(shap_row: pd.Series, feat_row: pd.Series, k: int = 8):
    top = shap_row.abs().sort_values(ascending=False).index[:k][::-1]
    fig, ax = plt.subplots(figsize=(7, 0.42 * k + 0.8))
    ax.barh([f"{f} = {feat_row[f]:,.4g}" for f in top], shap_row[top].values,
            color=[ORANGE if v > 0 else BLUE for v in shap_row[top].values])
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("SHAP contribution (orange raises the risk score, blue lowers it)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def show_reasons(reasons):
    for r in reasons:
        icon = "🔺" if r["shap"] > 0 else "🔻"
        st.markdown(f"{icon} **{r['reason']}**, {r['direction']} (SHAP {r['shap']:+.4f})")


def explanation_block(art, scored_row_df, known_history=None, manual_history=None, key="", prior_history=None, context=None):
    sv, Xt, reasons = AL.explain_rows(scored_row_df, art, known_history, manual_history, prior_history=prior_history, context=context)
    if sv is None:
        st.info("This transaction type is not scored by the model, so there is nothing to explain.")
        return
    idx = scored_row_df.index[0]
    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.pyplot(shap_chart(sv.loc[idx], Xt.loc[idx]), clear_figure=True)
    with c2:
        st.markdown("**Why was this transaction scored like this?**")
        show_reasons(reasons[idx])
        ex = art["explainer"]
        st.caption(f"Base value (average model output) {ex.expected_value:.4f} + sum of contributions "
                   f"{sv.loc[idx].sum():+.4f} = model output {ex.expected_value + sv.loc[idx].sum():.4f} "
                   f"({ex.output_space}). Exact TreeSHAP.")


# ------------------------------------------------------------------ pages
def page_overview(art):
    st.title("🔎 FraudLens AI")
    st.markdown("#### Turning Financial Data into Fraud Intelligence")
    st.markdown("**Explainable Mobile-Money Fraud Investigation Assistant** (Field 03 · ID 11): ranks suspicious mobile-money "
                "transactions for human investigation and explains amount and sequence anomalies in a review panel.")
    st.warning(AL.DISCLAIMER)
    card, t = art["card"], art["tiers"]
    m = card["test_metrics"]
    c = st.columns(5)
    c[0].metric("Model", card["model"].split(" (")[0])
    c[1].metric("Fraud recall (test)", f"{m['recall']:.2%}")
    c[2].metric("Precision (test)", f"{m['precision']:.2%}")
    c[3].metric("PR-AUC (test)", f"{m['pr_auc']:.4f}")
    c[4].metric("Missed / false alarms", f"{m['fn']} / {m['fp']}")
    st.subheader("Risk tiers (thresholds chosen on validation data)")
    lines = [f"* 🔴 **High (alert)**: risk score ≥ {t['high_threshold']:.4f} (≥ 95 % precision on validation)"]
    if "Medium" in AL.tier_names(t):
        lines.append(f"* 🟠 **Medium (watch list)**: ≥ {t['medium_threshold']:.4f} (band with validated lift)")
    else:
        lines.append("* 🟠 **Medium**: not used. On validation, no score band below High was at least 5× more likely to be fraud "
                     "than average with ≥ 5 frauds, so a watch list would be mostly false alarms. With spare capacity, work further "
                     "down the ranked queue instead.")
    lines.append(f"* 🟢 **Low (no alert)**: below; model decision threshold {t['decision_threshold']:.4f}")
    st.markdown("\n".join(lines))
    st.caption("Scope: only TRANSFER and CASH_OUT are scored. PAYMENT, CASH_IN and DEBIT contain no fraud examples in PaySim, so the "
               "model cannot learn them; they are shown as 'Out of scope'.")
    tiers_path = AL.TABLES / "06_risk_tiers_test.csv"
    if tiers_path.exists():
        st.markdown("**False alarms and fraud recall per tier on the untouched test split**")
        st.dataframe(pd.read_csv(tiers_path), hide_index=True, use_container_width=True)
    q = art["queue"]
    st.subheader("How to use")
    st.markdown("1. **Investigation Queue**: open the highest-risk transactions, read the reasons, then record a decision.\n"
                "2. **Score New Transactions**: enter one transaction or upload a CSV. Inputs are validated, scored and explained.\n"
                "3. **Review Log**: every decision with investigator, time and note.\n\n"
                f"The queue holds {len(q):,} transactions from the untouched test split "
                f"({(q.tier == 'High').sum()} High" + (f", {(q.tier == 'Medium').sum()} Medium" if (q.tier == 'Medium').any() else "") +
                f", {(q.tier == 'Low').sum()} Low: the 500 highest-scoring non-alerted ones plus a random sample).")


def page_queue(art):
    st.title("📋 Investigation Queue")
    st.caption(AL.DISCLAIMER)
    q = art["queue"].copy()
    log = AL.load_reviews()
    status = AL.latest_status(log)
    q["review_status"] = q.transaction_ref.map(status).fillna("New")
    f1, f2, f3, f4 = st.columns(4)
    names = AL.tier_names(art["tiers"])
    tiers_sel = f1.multiselect("Tier", names, default=[n for n in names if n != "Low"])
    types_sel = f2.multiselect("Type", ["TRANSFER", "CASH_OUT"], default=["TRANSFER", "CASH_OUT"])
    status_sel = f3.multiselect("Review status", AL.REVIEW_STATUSES, default=AL.REVIEW_STATUSES)
    min_score = f4.slider("Minimum risk score", 0.0, 1.0, 0.0, 0.01)
    view = q[q.tier.isin(tiers_sel) & q.type.isin(types_sel) & q.review_status.isin(status_sel) & (q.risk_score >= min_score)]
    view = view.sort_values("risk_score", ascending=False)
    st.markdown(f"**{len(view):,} transactions** match, ranked by risk score (highest first).")
    show = view[["transaction_ref", "risk_score", "tier", "review_status", "type", "amount", "step", "reason_1"]].copy()
    show["tier"] = show.tier.map(TIER_ICON)
    st.dataframe(show.head(500), hide_index=True, use_container_width=True,
                 column_config={"risk_score": st.column_config.ProgressColumn("risk score", min_value=0.0, max_value=1.0, format="%.4f")})
    if view.empty:
        return
    ref = st.selectbox("Open a transaction for review", view.transaction_ref.head(500).tolist())
    row = q[q.transaction_ref == ref].iloc[0]
    st.divider()
    st.subheader(f"Transaction {ref}")
    a, b, c, d = st.columns(4)
    a.metric("Risk score (not a probability)", f"{row.risk_score:.4f}")
    b.metric("Tier", TIER_ICON[row.tier])
    c.metric("Model output", "Flagged for review" if row.predicted_suspicious else "Not flagged")
    d.metric("Review status", row.review_status)
    details = pd.DataFrame({"field": ["step (hour)", "type", "amount", "origin account", "origin balance before", "origin balance after",
                                      "destination account", "destination balance before", "destination balance after"],
                            "value": [row.step, row.type, f"{row.amount:,.2f}", row.nameOrig, f"{row.oldbalanceOrg:,.2f}", f"{row.newbalanceOrig:,.2f}",
                                      row.nameDest, f"{row.oldbalanceDest:,.2f}", f"{row.newbalanceDest:,.2f}"]})
    st.dataframe(details, hide_index=True, use_container_width=False)
    valid, X = AL.queue_row_features(art, ref)
    h = X.iloc[0]
    st.markdown(f"**Sequence context (destination history from earlier steps):** "
                f"{'first-ever transaction to this destination' if h.dest_is_new else f'{h.dest_prior_txn_count:.0f} earlier incoming transactions, last one {h.dest_steps_since_last:.0f} steps ago, usual amount {h.dest_prior_amount_mean:,.0f}'}")
    scored = AL.score_transactions(valid, art, known_history=art["qhist"])
    explanation_block(art, scored, known_history=art["qhist"], key=ref)
    if st.toggle("Show ground-truth label (evaluation / demo only; an investigator would not see this)", key=f"gt_{ref}"):
        st.info(f"PaySim label: {'FRAUD' if row.isFraud == 1 else 'legitimate'}")
    st.markdown("#### Record your decision")
    with st.form(f"review_{ref}"):
        s1, s2 = st.columns([1, 1])
        new_status = s1.selectbox("Status", AL.REVIEW_STATUSES, index=AL.REVIEW_STATUSES.index(row.review_status))
        who = s2.text_input("Investigator", value="")
        note = st.text_area("Investigation notes", placeholder="e.g. Contacted customer; account takeover confirmed → escalated")
        if st.form_submit_button("💾 Save decision"):
            AL.save_review(ref, new_status, who, note, float(row.risk_score), row.tier)
            st.success(f"Saved: {ref} → {new_status}")
    past = log[log.transaction_ref == ref]
    if not past.empty:
        st.markdown("**Previous decisions for this transaction**")
        st.dataframe(past.sort_values("timestamp", ascending=False), hide_index=True, use_container_width=True)


TEMPLATE = pd.DataFrame([
    {"step": 210, "type": "TRANSFER", "amount": 181000.0, "nameOrig": "C1000000001", "oldbalanceOrg": 181000.0, "newbalanceOrig": 0.0,
     "nameDest": "C2000000001", "oldbalanceDest": 0.0, "newbalanceDest": 0.0},
    {"step": 210, "type": "CASH_OUT", "amount": 9500.0, "nameOrig": "C1000000002", "oldbalanceOrg": 60000.0, "newbalanceOrig": 50500.0,
     "nameDest": "C2000000002", "oldbalanceDest": 100000.0, "newbalanceDest": 109500.0},
    {"step": 211, "type": "PAYMENT", "amount": 120.5, "nameOrig": "C1000000003", "oldbalanceOrg": 500.0, "newbalanceOrig": 379.5,
     "nameDest": "M3000000001", "oldbalanceDest": 0.0, "newbalanceDest": 0.0}])


def results_block(art, valid, problems, known_history=None, manual_history=None, prior_history=None):
    if problems:
        st.error(f"{len(problems)} input problem(s) found. Invalid rows were NOT scored:")
        st.dataframe(pd.DataFrame(problems), hide_index=True, use_container_width=True)
    if valid is None or valid.empty:
        return
    scored = AL.score_transactions(valid, art, known_history, manual_history, prior_history)
    st.success(f"Scored {scored.risk_score.notna().sum()} transaction(s); {int((scored.tier == 'Out of scope').sum())} out of scope.")
    view = scored[["step", "type", "amount", "nameDest", "risk_score", "tier", "predicted_suspicious", "history_source", "model_note"]].copy()
    view["tier"] = view.tier.map(TIER_ICON)
    st.dataframe(view, hide_index=True, use_container_width=True)
    st.download_button("⬇️ Download scored transactions (CSV)", scored.to_csv(index=False).encode(), "scored_transactions.csv")
    in_scope = scored[scored.risk_score.notna()]
    for idx in in_scope.index[:10]:
        r = in_scope.loc[idx]
        with st.expander(f"Explanation: {r.type} {r.amount:,.2f} → risk {r.risk_score:.4f} ({r.tier})", expanded=len(in_scope) == 1):
            explanation_block(art, in_scope.loc[[idx]], known_history, manual_history, key=f"x{idx}",
                              prior_history=prior_history, context=valid)


def page_score(art):
    st.title("🔎 Score New Transactions")
    st.caption("Inputs are validated (required fields, types, ranges, missing values, unknown categories) before scoring. "
               "Features are built with the same code as training.")
    tab1, tab2 = st.tabs(["Single transaction", "CSV upload (batch)"])
    with tab1:
        with st.form("single"):
            c1, c2, c3 = st.columns(3)
            step = c1.number_input("step (simulated hour, ≥ 1)", min_value=1, value=210, step=1)
            ttype = c2.selectbox("type", ["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN", "DEBIT"])
            amount = c3.number_input("amount", min_value=0.0, value=181000.0, step=100.0, format="%.2f")
            c4, c5 = st.columns(2)
            ob_o = c4.number_input("origin balance before", min_value=0.0, value=181000.0, format="%.2f")
            nb_o = c5.number_input("origin balance after", min_value=0.0, value=0.0, format="%.2f")
            c6, c7 = st.columns(2)
            ob_d = c6.number_input("destination balance before", min_value=0.0, value=0.0, format="%.2f")
            nb_d = c7.number_input("destination balance after", min_value=0.0, value=0.0, format="%.2f")
            hist_mode = st.radio("Destination history (sequence features)",
                                 ["New destination (never received money before)", "Known history (enter below)", "Unknown"], horizontal=True)
            h1, h2, h3 = st.columns(3)
            prior_n = h1.number_input("earlier incoming transactions", min_value=0, value=5, step=1)
            since = h2.number_input("steps since last incoming", min_value=0, value=24, step=1)
            prior_mean = h3.number_input("usual incoming amount", min_value=0.0, value=150000.0, format="%.2f")
            go = st.form_submit_button("Score and explain")
        if go:
            raw = pd.DataFrame([{"step": step, "type": ttype, "amount": amount, "oldbalanceOrg": ob_o, "newbalanceOrig": nb_o,
                                 "oldbalanceDest": ob_d, "newbalanceDest": nb_d, "nameOrig": "C_MANUAL", "nameDest": "C_MANUAL_DEST"}])
            valid, problems = AL.validate_transactions(raw)
            if hist_mode.startswith("New"):
                manual = {"dest_prior_txn_count": 0, "dest_prior_amount_mean": 0, "dest_steps_since_last": None}
            elif hist_mode.startswith("Known"):
                manual = {"dest_prior_txn_count": prior_n, "dest_prior_amount_mean": prior_mean, "dest_steps_since_last": since}
            else:
                manual = {"unknown": True}
            results_block(art, valid, problems, manual_history=manual)
    with tab2:
        st.markdown("Required columns: `" + "`, `".join(AL.REQUIRED) + "` · optional: `nameOrig`, `nameDest` "
                    "(the destination is used to compute history between rows of the same file).")
        st.download_button("⬇️ Download a template CSV", TEMPLATE.to_csv(index=False).encode(), "transactions_template.csv")
        st.markdown("**Destination history** (sequence features). An uploaded file usually does not contain a destination's full "
                    "past, so choose explicitly how history is handled:")
        mode = st.radio("History source", list(AL.HISTORY_MODES), format_func=lambda k: AL.HISTORY_MODES[k], index=0, key="hist_mode")
        prior = None
        if mode == "batch":
            st.warning("Partial history: a destination that appears for the first time in this file is treated as 'never seen before', "
                       "which raises its risk score. Use this only if the file contains the complete history.")
        if mode == "batch+prior":
            hup = st.file_uploader("Prior-history summary (CSV): " + ", ".join(AL.PRIOR_HISTORY_COLUMNS), type=["csv"], key="prior")
            if hup is None:
                st.info("Upload the prior-history summary to continue.")
                return
            hdf, hprob = AL.read_uploaded_csv(hup.getvalue())
            prior, hprob2 = AL.validate_prior_history(hdf) if hdf is not None else (None, [])
            if hprob or hprob2:
                st.error("The prior-history file has problems:")
                st.dataframe(pd.DataFrame(hprob + hprob2), hide_index=True, use_container_width=True)
                return
        up = st.file_uploader("Upload transactions (CSV)", type=["csv"])
        if up is not None:
            raw, read_problems = AL.read_uploaded_csv(up.getvalue())     # empty / malformed / too large → friendly message
            if read_problems:
                st.error(read_problems[0]["message"]); return
            valid, problems = AL.validate_transactions(raw)
            manual = {"unknown": True} if mode == "unknown" else None
            results_block(art, valid, problems, manual_history=manual, prior_history=prior)


def page_model(art):
    st.title("📊 Model & Explainability")
    card = art["card"]
    st.markdown(f"**Final model:** {card['model']} · selected by **{card['selection']}** · trained on {card['trained_on']}.")
    st.markdown(f"**Score:** {art['tiers']['score_label']}. SHAP output space: {card['shap_output_space']}.")
    img = AL.XAI_DIR / "07_shap_global.png"
    if img.exists():
        st.image(str(img), caption="Global SHAP importance and summary (test sample)")
    for name, title in [("05_default_vs_tuned_validation.csv", "Default vs tuned models (validation)"),
                        ("06_test_metrics.csv", "Final model on the untouched test split"),
                        ("06_ablation_no_balances.csv", "Honesty check: without balance features (synthetic-data artifact)")]:
        p = AL.TABLES / name
        if p.exists():
            st.markdown(f"**{title}**")
            st.dataframe(pd.read_csv(p), hide_index=True, use_container_width=True)
    st.info("Limitations: PaySim is synthetic and fraud rows carry a balance signature; real-world performance will be lower. "
            "Explanations describe the model, not causes. Scores are uncalibrated risk scores.")


def page_log(art):
    st.title("📝 Review Log")
    log = AL.load_reviews()
    if log.empty:
        st.info("No decisions recorded yet. Open a transaction in the Investigation Queue to record one.")
        return
    c = st.columns(len(AL.REVIEW_STATUSES))
    latest = AL.latest_status(log)
    for i, s in enumerate(AL.REVIEW_STATUSES):
        c[i].metric(s, sum(v == s for v in latest.values()))
    st.dataframe(log.sort_values("timestamp", ascending=False), hide_index=True, use_container_width=True)
    st.download_button("⬇️ Download review log (CSV)", log.to_csv(index=False).encode(), "review_log.csv")


PAGES = {"🏠 Overview": page_overview, "📋 Investigation Queue": page_queue, "🔎 Score New Transactions": page_score,
         "📊 Model & Explainability": page_model, "📝 Review Log": page_log}


def main():
    try:
        art = artifacts()
    except FileNotFoundError as e:
        st.error(f"Model artifacts not found ({e.filename}). Run 02_Machine_Learning.ipynb first (section 08 saves them).")
        st.stop()
    st.sidebar.title("🔎 FraudLens AI")
    st.sidebar.caption("Turning Financial Data into Fraud Intelligence")
    page = st.sidebar.radio("Go to", list(PAGES))
    st.sidebar.caption(AL.DISCLAIMER)
    PAGES[page](art)


main()
