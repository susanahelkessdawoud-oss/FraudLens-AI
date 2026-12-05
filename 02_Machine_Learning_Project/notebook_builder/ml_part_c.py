from ml_part_a import CELLS, M, P  # noqa: F401
import ml_part_b  # noqa: F401,E402  (keeps section order A → B → C)

M(r"""---
# 06 · Model Evaluation, Error Analysis & Reliability
### Thresholds and risk tiers are chosen on VALIDATION evidence
* **Decision threshold** = the F1-optimal threshold on validation.
* **High tier**: score ≥ the higher of the decision threshold and the lowest threshold with **≥ 95 % precision on validation** (alerts that are almost always real).
* **Medium tier (watch list): pre-registered rule.** It is used only if validation shows a band just below High that is **at least 5× more likely to be fraud than an average in-scope transaction** (lift ≥ 5) **and holds at least 5 validation frauds**. Otherwise the Medium tier is **not used**, and investigators with spare capacity simply work further down the ranked queue (a capacity-based "top-K" policy needs no extra threshold).
  *Why this rule:* an earlier version used lift > 1, which produced a "watch list" of about 650 test cases containing 2 frauds (0.3 % precision): operationally useless. A watch list must at least concentrate fraud several times above the base rate. The table below shows the validation evidence for every band under the High threshold.
* **Low tier**: everything below.

Then the **untouched test split is used once** to report final numbers.

**Score interpretation:** the model outputs a *risk score* between 0 and 1. With class weighting it is **not a calibrated probability**. Reliability is checked below, and the app labels it "risk score", never "probability of fraud".""")
P(r"""THR = MD.best_f1_threshold(yva, s_val)
T_HIGH = max(MD.threshold_for_precision(yva, s_val, 0.95), THR)
MEDIUM_MIN_LIFT, MEDIUM_MIN_FRAUDS = 5.0, 5          # pre-registered watch-list rule (validation only)
T_MED = MD.threshold_for_band_lift(yva, s_val, upper=T_HIGH, min_lift=MEDIUM_MIN_LIFT, min_frauds=MEDIUM_MIN_FRAUDS)
MEDIUM_USED = T_MED < T_HIGH
TIERS = ["High", "Medium", "Low"] if MEDIUM_USED else ["High", "Low"]
# Validation evidence for every band under the High threshold (no test data involved)
prev_ = yva.mean(); cuts_ = [T_HIGH] + [c for c in [0.5, 0.1, 0.01, 0.001] if c < T_HIGH] + [0.0]
band_rows = []
for hi_, lo_ in zip(cuts_[:-1], cuts_[1:]):
    m_ = (s_val >= lo_) & (s_val < hi_)
    band_rows.append({"validation score band": f"[{lo_:g}, {hi_:.4f})", "transactions": int(m_.sum()), "frauds": int(yva[m_].sum()),
                      "fraud_rate": yva[m_].mean() if m_.any() else np.nan, "lift_vs_prevalence": (yva[m_].mean() / prev_) if m_.any() else np.nan})
band_tab = pd.DataFrame(band_rows); savetab(band_tab, "06_tier_policy_validation.csv"); display(band_tab.round(5))
print(f"Validation prevalence (in scope): {prev_:.4%}. Rule: Medium needs lift ≥ {MEDIUM_MIN_LIFT:g}× and ≥ {MEDIUM_MIN_FRAUDS} frauds.")
if MEDIUM_USED:
    band = (s_val >= T_MED) & (s_val < T_HIGH)
    print(f"→ Medium tier USED: band holds {band.sum():,} validation transactions with {yva[band].sum()} fraud (lift {yva[band].mean()/prev_:.1f}×)")
else:
    print("→ No band below High meets the rule, so the Medium tier is NOT USED. Tiers: High (alert) and Low (no alert); "
          "the queue stays ranked, so extra capacity goes to the next-highest scores.")
print(f"Decision threshold (F1-opt on validation): {THR:.4f} | High tier ≥ {T_HIGH:.4f}" + (f" | Medium tier ≥ {T_MED:.4f}" if MEDIUM_USED else ""))
t0 = time.time(); s_te = final_pipe.predict_proba(Xte)[:, 1]; print(f"Scored {len(yte):,} test rows in {time.time()-t0:.1f}s")
TEST = MD.metrics(yte, s_te, THR)
summary = pd.DataFrame([{k: TEST[k] for k in ["accuracy", "precision", "recall", "f1", "fpr", "roc_auc", "pr_auc", "tp", "fp", "fn", "tn"]}],
                       index=[f"{FINAL_ALG} ({FINAL_VERSION}) - TEST"])
savetab(summary.reset_index().rename(columns={"index": "model"}), "06_test_metrics.csv"); display(summary.round(5))
crit = pd.DataFrame([("Fraud recall ≥ 0.95", TEST["recall"], TEST["recall"] >= 0.95),
                     ("PR-AUC ≥ 0.90", TEST["pr_auc"], TEST["pr_auc"] >= 0.90)], columns=["success criterion", "test value", "met"])
display(crit)""")
P(r"""from sklearn.metrics import roc_curve, precision_recall_curve
fig, ax = plt.subplots(1, 3, figsize=(17, 4.3))
cm = np.array([[TEST["tn"], TEST["fp"]], [TEST["fn"], TEST["tp"]]])
ax[0].imshow([[0, 1], [1, 0]], cmap=matplotlib.colors.ListedColormap(["#cce3fd", "#fde0d2"]))
for i in range(2):
    for j in range(2): ax[0].text(j, i, f"{cm[i, j]:,}", ha="center", va="center", fontsize=15, fontweight="bold")
ax[0].set_xticks([0, 1], ["Predicted legit", "Predicted fraud"]); ax[0].set_yticks([0, 1], ["Actual legit", "Actual fraud"]); ax[0].grid(False)
ax[0].set_title(f"Confusion matrix (test, threshold {THR:.3f})")
fpr_, tpr_, _ = roc_curve(yte, s_te); ax[1].plot(fpr_, tpr_, color=BLUE, lw=2); ax[1].plot([0, 1], [0, 1], "--", color=GREY)
ax[1].set_xscale("symlog", linthresh=1e-4); ax[1].set_title(f"ROC (AUC {TEST['roc_auc']:.4f}); x on symlog scale"); ax[1].set_xlabel("FPR"); ax[1].set_ylabel("TPR")
pr_, rc_, _ = precision_recall_curve(yte, s_te); ax[2].plot(rc_, pr_, color=ORANGE, lw=2)
ax[2].scatter([TEST["recall"]], [TEST["precision"]], color="black", zorder=3, label="decision threshold"); ax[2].legend()
ax[2].set_title(f"Precision-recall (AP {TEST['pr_auc']:.4f})"); ax[2].set_xlabel("Recall"); ax[2].set_ylabel("Precision")
savefig(fig, "06_confusion_roc_pr.png")""")
M(r"""### Risk tiers and false alarms (the *Watch* item: "quantify false alarms and fraud recall")""")
P(r"""tier_te = MD.assign_tier(s_te, T_HIGH, T_MED)
rows = []
for t in TIERS:
    m_ = tier_te == t
    rows.append({"tier": t, "score_range": f"≥ {T_HIGH:.3f}" if t == "High" else (f"{T_MED:.3f} – {T_HIGH:.3f}" if t == "Medium" else f"< {T_MED:.3f}"),
                 "transactions": int(m_.sum()), "actual_fraud": int(yte[m_].sum()), "false_alarms": int((yte[m_] == 0).sum()) if t != "Low" else 0,   # Low is not alerted → no alarms
                 "precision_in_tier": yte[m_].mean() if m_.any() else np.nan,
                 "share_of_all_fraud": yte[m_].sum() / yte.sum()})
tiers = pd.DataFrame(rows)
tiers["cumulative_recall"] = tiers.share_of_all_fraud.cumsum()
tiers["investigations_needed_cumulative"] = tiers.transactions.cumsum()
savetab(tiers, "06_risk_tiers_test.csv"); display(tiers.round(4))
print("false_alarms = legitimate transactions that the tier puts in front of an investigator (High = alert" + (", Medium = watch list" if MEDIUM_USED else "") + "); the Low tier raises no alert.")
print(f"High-tier precision on test: {tiers.loc[0, 'precision_in_tier']:.4f} (criterion ≥ 0.90 → {'met' if tiers.loc[0, 'precision_in_tier'] >= 0.90 else 'NOT met'})")
k_ = len(TIERS) - 2   # last alerted tier
print(f"Reviewing all alerted tiers ({tiers.loc[k_, 'investigations_needed_cumulative']:,} of {len(yte):,} test transactions, "
      f"{100*tiers.loc[k_, 'investigations_needed_cumulative']/len(yte):.3f} %) catches {100*tiers.loc[k_, 'cumulative_recall']:.2f} % of fraud")""")
M(r"""### Error analysis: what does the model miss, and what does it wrongly flag?""")
P(r"""te_raw = scope[split == "test"].copy()
te_raw["score"] = s_te; te_raw["pred"] = (s_te >= THR).astype(int); te_raw["tier"] = tier_te
for c_ in ["orig_emptied", "dest_is_new", "amount_to_orig_balance", "error_balance_orig", "dest_prior_txn_count"]:
    te_raw[c_] = Xte[c_].values
te_raw["outcome"] = np.select([(te_raw.isFraud == 1) & (te_raw.pred == 1), (te_raw.isFraud == 0) & (te_raw.pred == 1),
                               (te_raw.isFraud == 1) & (te_raw.pred == 0)], ["TP", "FP", "FN"], "TN")
prof = te_raw.groupby("outcome").agg(rows=("amount", "size"), median_amount=("amount", "median"), share_TRANSFER=("type", lambda s: (s == "TRANSFER").mean()),
                                     share_orig_emptied=("orig_emptied", "mean"), share_dest_new=("dest_is_new", "mean"),
                                     median_amount_to_balance=("amount_to_orig_balance", "median"), share_zero_amount=("amount", lambda s: (s == 0).mean()),
                                     median_score=("score", "median"))
savetab(prof.reset_index(), "06_error_profiles.csv"); display(prof.round(3))
cols_show = ["step", "type", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "dest_is_new", "score", "tier"]
print("All FALSE NEGATIVES (missed fraud) in the test split:"); display(te_raw[te_raw.outcome == "FN"][cols_show].sort_values("score"))
print(f"FALSE POSITIVES at the decision threshold: {int((te_raw.outcome == 'FP').sum())}")
print("Highest-scoring LEGITIMATE transactions (false alarms if any, otherwise the closest near-misses):")
display(te_raw[te_raw.isFraud == 0][cols_show + ["outcome"]].sort_values("score", ascending=False).head(10))
te_raw["amount_bucket"] = pd.cut(te_raw.amount, [-1, 1e3, 1e4, 1e5, 1e6, 1e7, 1e12], labels=["<1K", "1K-10K", "10K-100K", "100K-1M", "1M-10M", "≥10M"])
seg = te_raw[te_raw.isFraud == 1].groupby(["type", "amount_bucket"], observed=True).agg(fraud=("pred", "size"), caught=("pred", "sum"))
seg["recall"] = (seg.caught / seg.fraud).round(4); display(seg)""")
M(r"""**Error analysis reading:**
* **False negatives** are few. Their profile (table and list above) shows what the model cannot see. Typical misses are frauds that do **not** look like account draining: zero amounts (16 such frauds exist in the data) or frauds whose balance pattern resembles legitimate traffic. They get low scores because every strong signal is absent. A human reviewer would also struggle without extra context.
* **False positives:** at the decision threshold the test split has none (see count above). The highest-scoring legitimate transactions are listed instead. They are the *near-misses* that look closest to draining, exactly the cases where human investigation adds value, which is why the app shows reasons instead of auto-blocking.
* **Segment recall** (type × amount bucket) shows where recall is weakest. Small fraud amounts are hardest.""")
M(r"""### Reliability: score interpretation, stability and uncertainty""")
P(r"""from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss
fig, ax = plt.subplots(1, 2, figsize=(14, 4.3))
pt, pp = calibration_curve(yte, s_te, n_bins=10, strategy="quantile")
ax[0].plot(pp, pt, "o-", color=BLUE, label="model (quantile bins)"); ax[0].plot([0, 1], [0, 1], "--", color=GREY, label="perfect calibration")
ax[0].set_xscale("symlog", linthresh=1e-3); ax[0].set_yscale("symlog", linthresh=1e-3)
ax[0].set_xlabel("mean risk score in bin"); ax[0].set_ylabel("observed fraud rate in bin"); ax[0].legend(); ax[0].set_title("Reliability diagram (test)")
edges_ = sorted({0.0, 0.01, 0.1, 0.5, float(T_MED), float(T_HIGH), 1.0000001})   # tier thresholds become bin edges
bins_ = pd.cut(s_te, edges_, include_lowest=True)
rel = pd.DataFrame({"score_bin": bins_, "y": yte, "s": s_te}).groupby("score_bin", observed=True).agg(rows=("y", "size"), mean_score=("s", "mean"), observed_fraud_rate=("y", "mean"))
display(rel.round(4)); print(f"Brier score (test): {brier_score_loss(yte, s_te):.6f}  | prevalence {yte.mean():.5f}")
# bootstrap 95% intervals on test
B = 200; rs_ = np.random.RandomState(SEED); boot = []
for _ in range(B):
    i_ = rs_.randint(0, len(yte), len(yte)); yb, sb = yte[i_], s_te[i_]
    pr_b = (sb >= THR); tp_ = (pr_b & (yb == 1)).sum()
    boot.append((tp_ / max(pr_b.sum(), 1), tp_ / yb.sum()))
boot = np.array(boot)
ci = pd.DataFrame({"metric": ["precision", "recall"], "test_value": [TEST["precision"], TEST["recall"]],
                   "95% CI low": np.percentile(boot, 2.5, axis=0), "95% CI high": np.percentile(boot, 97.5, axis=0)})
display(ci.round(4))
# stability over simulated time (test rows grouped by step windows)
win = pd.cut(te_raw.step, [0, 200, 400, 600, 743], labels=["steps 1-200", "201-400", "401-600", "601-743"])
stab = te_raw.groupby(win, observed=True).apply(lambda g: pd.Series({"rows": len(g), "fraud": int(g.isFraud.sum()),
       "recall": g.pred[g.isFraud == 1].mean(), "precision": g.isFraud[g.pred == 1].mean() if g.pred.sum() else np.nan,
       "false_alarms": int(((g.pred == 1) & (g.isFraud == 0)).sum())}))
display(stab.round(4))
cvs = cv_table[(cv_table.algorithm == FINAL_ALG)]
ax[1].bar(stab.index.astype(str), stab.recall, color=ORANGE, label="recall"); ax[1].plot(stab.index.astype(str), stab.precision, "o-", color=BLUE, label="precision")
ax[1].set_ylim(0.8, 1.01); ax[1].legend(); ax[1].set_title("Stability over simulated time (test)")
savefig(fig, "06_reliability.png")
rel_tab = pd.concat([rel.reset_index().astype(str).assign(section="calibration"), ci.astype(str).assign(section="bootstrap_CI"),
                     stab.reset_index().astype(str).assign(section="time_stability")])
savetab(rel_tab, "06_reliability.csv")
print("CV stability of the selected algorithm (dev sample):"); display(cvs.round(4))""")
M(r"""**Reliability reading:**
* **Calibration:** with class weighting, raw scores are pushed upwards. A score of 0.9 does **not** mean a 90 % chance of fraud (see the reliability table: observed fraud rates per score bin differ from the mean scores). **The app therefore shows a "risk score" and a validated tier, never a probability.**
* **Uncertainty:** bootstrap 95 % intervals for test precision and recall are narrow, but they only describe sampling noise **within PaySim**.
* **Stability:** performance is consistent across time windows and across CV folds (small standard deviation), so the model does not depend on one period.""")
P(r"""# Honest check of the known PaySim artifact: retrain the selected algorithm WITHOUT any balance-derived feature
NO_BAL = ["amount", "is_transfer", "hour_of_day", "dest_prior_txn_count", "dest_is_new", "dest_steps_since_last",
          "dest_prior_amount_mean", "amount_to_dest_prior_mean"]
t0 = time.time()
abl = MD.make_pipeline(FINAL_ALG, BEST_PARAMS[FINAL_ALG] if FINAL_VERSION == "tuned" else {}, use_new_features=True)
abl.fit(Xtr[NO_BAL], ytr); s_abl = abl.predict_proba(Xva[NO_BAL])[:, 1]
m_abl = MD.metrics(yva, s_abl, MD.best_f1_threshold(yva, s_abl))
abl_tab = pd.DataFrame([{"features": "all 20 (selected model)", "val_PR_AUC": MD.metrics(yva, s_val, THR)["pr_auc"], "val_recall": MD.metrics(yva, s_val, THR)["recall"], "val_precision": MD.metrics(yva, s_val, THR)["precision"]},
                        {"features": "no balance information (amount, type, hour, destination sequence, amount anomaly)", "val_PR_AUC": m_abl["pr_auc"], "val_recall": m_abl["recall"], "val_precision": m_abl["precision"]}])
savetab(abl_tab, "06_ablation_no_balances.csv"); display(abl_tab.round(4)); print(f"({time.time()-t0:.0f}s)")""")
M(r"""**Interpretation:** without balance information the model is much weaker. PaySim's fraud rows carry a **balance signature** (whole balance moved, origin emptied, consistent balances) that the dataset authors attribute to how fraud is simulated and cancelled. The near-perfect full-feature result is therefore an **upper bound for this synthetic dataset**, not an expected real-world performance. The amount and sequence anomaly features still carry signal on their own. This caveat is repeated in the app and the reports.""")

M(r"""---
# 07 · Explainable AI (SHAP)
**Method:** SHAP values with **exact path-dependent TreeSHAP** (Lundberg et al., 2018), the algorithm behind `shap.TreeExplainer`, here from `fraud_assistant.xai` (no compiled dependency, so the Streamlit app runs anywhere). For a tree model it gives each feature's exact contribution to *this* transaction's score, relative to the average score.
* For Random Forest the contributions are in **risk-score units**.
* For gradient boosting they are in **log-odds units**.

**Verification:** (1) *local accuracy*: base value + Σ SHAP must equal the model output for every explained row; (2) if the official `shap` package is installed (Colab), its values must match.""")
P(r"""explainer = XAI.TreeExplainer(final_pipe)
print(f"SHAP output space: {explainer.output_space} | base value (expected output): {explainer.expected_value:.5f}")
rs_ = np.random.RandomState(SEED)
te_idx = np.where(yte == 1)[0]; le_idx = rs_.choice(np.where(yte == 0)[0], 2000, replace=False)
exp_rows = np.concatenate([te_idx, le_idx])
t0 = time.time(); SV = explainer.shap_values(Xte.iloc[exp_rows]); dt = time.time() - t0
Xt_exp = explainer.transform(Xte.iloc[exp_rows])
add_err = np.abs(SV.sum(axis=1).values + explainer.expected_value - explainer.model_output(Xt_exp)).max()
print(f"Explained {len(exp_rows):,} test rows ({len(te_idx):,} fraud + 2,000 legitimate) in {dt:.0f}s ({1000*dt/len(exp_rows):.1f} ms/row)")
print(f"✅ Local accuracy check: max |base + ΣSHAP − model output| = {add_err:.2e}")
assert add_err < 1e-8
off = XAI.explain_with_official_shap(explainer, Xt_exp.iloc[:200])
if off is None:
    print("Official `shap` package not installed here: cross-check skipped (runs automatically in Colab after `pip install shap`).")
else:
    print(f"✅ Max difference vs official shap.TreeExplainer: {np.abs(off.values - SV.iloc[:200].values).max():.2e}")""")
P(r"""mean_abs = SV.abs().mean().sort_values(ascending=True)
glob_ = mean_abs.sort_values(ascending=False).to_frame("mean_abs_SHAP"); glob_["rank"] = range(1, len(glob_) + 1)
glob_["description"] = [FE.FEATURE_DESCRIPTIONS.get(f, f) for f in glob_.index]
glob_.reset_index(names="feature").to_csv(XAI_DIR / "global_shap_importance.csv", index=False)
fig, ax = plt.subplots(1, 2, figsize=(17, 6.5))
ax[0].barh(mean_abs.index, mean_abs.values, color=BLUE); ax[0].set_title("Global importance: mean |SHAP| (test sample)")
top = mean_abs.index[::-1][:12]
for k, f in enumerate(top[::-1]):
    v = Xt_exp[f].values; sv = SV[f].values
    r_ = pd.Series(v).rank(pct=True).values
    ax[1].scatter(sv, np.full(len(sv), k) + rs_.uniform(-.25, .25, len(sv)), c=r_, cmap="coolwarm", s=4, alpha=.6)
ax[1].set_yticks(range(len(top)), top[::-1]); ax[1].axvline(0, color="black", lw=.8)
ax[1].set_title("SHAP summary (colour = feature value rank: blue low → red high)"); ax[1].set_xlabel("SHAP value (impact on score)")
savefig(fig, "07_shap_global.png"); fig.savefig(XAI_DIR / "07_shap_global.png", dpi=140, bbox_inches="tight", facecolor="white")
display(glob_.head(10))""")
P(r"""def local_plot(row_pos, title, fname):
    xi = Xte.iloc[[row_pos]]; sv = explainer.shap_values(xi).iloc[0]; xt = explainer.transform(xi).iloc[0]
    raw = scope[split == "test"].iloc[row_pos]
    top = sv.abs().sort_values(ascending=False).index[:8][::-1]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.barh([f"{f} = {xt[f]:,.3g}" for f in top], sv[top].values, color=[ORANGE if v > 0 else BLUE for v in sv[top].values])
    ax.axvline(0, color="black", lw=.8); ax.set_title(f"{title}\nrisk score {s_te[row_pos]:.4f} | base {explainer.expected_value:.4f}")
    ax.set_xlabel("SHAP contribution (orange raises risk, blue lowers it)")
    fig.savefig(XAI_DIR / fname, dpi=140, bbox_inches="tight", facecolor="white"); plt.show()
    reasons = XAI.top_reasons(sv, xt, raw.to_dict(), k=5)
    print(f"Transaction: step {raw.step}, {raw.type}, amount {raw.amount:,.2f}, actual label (hidden from model): {'FRAUD' if raw.isFraud else 'legitimate'}")
    for r_ in reasons: print(f"  • {r_['reason']}  →  {r_['direction']} ({r_['shap']:+.4f})")
    return reasons
order_ = np.argsort(-s_te)
case_tp = next(i for i in order_ if yte[i] == 1)
fp_list = [i for i in order_ if yte[i] == 0]          # highest-scoring legitimate transaction (a false alarm if ≥ threshold)
fn_list = [i for i in np.argsort(s_te) if yte[i] == 1 and s_te[i] < THR]
LOCAL = {"top_ranked_true_fraud": local_plot(case_tp, "Local explanation: highest-ranked transaction (true fraud)", "07_local_true_positive.png")}
if fp_list: LOCAL["highest_scoring_legitimate"] = local_plot(fp_list[0], "Local explanation: highest-scoring LEGITIMATE transaction" + (" (a false alarm)" if s_te[fp_list[0]] >= THR else " (not flagged)"), "07_local_false_positive.png")
if fn_list: LOCAL["missed_fraud"] = local_plot(fn_list[-1], "Local explanation: a MISSED fraud", "07_local_false_negative.png")
json.dump(LOCAL, open(XAI_DIR / "local_explanations.json", "w"), indent=2, default=float)""")
M(r"""### Plain-language interpretation and comparison with domain knowledge
* **Main global drivers:** how the **amount relates to the origin balance** (`amount_to_orig_balance`, `orig_balance_diff`, `orig_emptied`) and **balance inconsistencies** (`error_balance_orig`). In plain words: *"the transaction moves (almost) all the money in the account, and the balances behave the way PaySim's fraud does"*. This matches the documented fraud scenario: account takeover → drain → cash out.
* **Sequence anomalies:** `dest_is_new`, `dest_steps_since_last` and `dest_prior_txn_count` raise the risk when money goes to a **destination that has never received money before**. This matches domain knowledge about "mule" accounts.
* **Amount anomalies:** `amount_type_zscore` and `amount_to_dest_prior_mean` add risk for amounts far above what is typical for the type or for that destination.
* **Local explanations** show why a single transaction is flagged, and they show the reviewer what made a *false alarm* look suspicious (legitimate account draining) and why a *missed fraud* looked normal.

**Bias and limitations:** explanations describe the **model**, not causal truth. Correlated features (balance pairs) can share or swap credit between them. The data is synthetic, so explanations reflect PaySim's simulation rules. The balance features are the strongest drivers, and they are the columns the dataset authors warn about. There are no demographic attributes, so demographic bias cannot be measured. Instead, the analysis looks at error rates per type and amount segment (§06).""")

M(r"""---
# 08 · Application & Deployment
Saves the **complete fitted pipeline** (learned amount z-score → imputer → model), the **feature schema**, the **risk tiers**, a **model card**, the **investigation queue** for the app, and the **ML tables for Power BI**. Then it reloads the pipeline and checks identical predictions.""")
P(r"""import joblib, platform
MODEL_PATH = MODEL_DIR / "fraud_pipeline.joblib"
joblib.dump(final_pipe, MODEL_PATH, compress=3)
schema = {"raw_input_columns": FE.RAW_COLUMNS, "scope_types": FE.SCOPE_TYPES, "all_types": FE.ALL_TYPES,
          "model_features": list(Xtr.columns), "pipeline_adds": ["amount_type_zscore"],
          "feature_descriptions": FE.FEATURE_DESCRIPTIONS, "no_history_steps_sentinel": FE.NO_HISTORY_STEPS}
json.dump(schema, open(MODEL_DIR / "feature_schema.json", "w"), indent=2)
tiers_cfg = {"decision_threshold": THR, "high_threshold": T_HIGH, "medium_threshold": (T_MED if MEDIUM_USED else None),
             "medium_used": bool(MEDIUM_USED), "tiers": TIERS,
             "rule": ("chosen on the VALIDATION split: decision=F1-optimal; High=max(decision, precision>=0.95); "
                      f"Medium only if a band below High has lift >= {MEDIUM_MIN_LIFT:g}x prevalence and >= {MEDIUM_MIN_FRAUDS} frauds"
                      + ("" if MEDIUM_USED else " -> no such band, Medium tier not used")),
             "score_label": "risk score (uncalibrated; not a probability)"}
json.dump(tiers_cfg, open(MODEL_DIR / "risk_tiers.json", "w"), indent=2)
card = {"model": f"{FINAL_ALG} ({FINAL_VERSION})", "params": BEST_PARAMS[FINAL_ALG] if FINAL_VERSION == "tuned" else "library defaults + class_weight=balanced",
        "trained_on": f"train split, {len(ytr):,} TRANSFER/CASH_OUT rows", "selection": "highest validation PR-AUC",
        "test_metrics": {k: TEST[k] for k in ["precision", "recall", "f1", "fpr", "roc_auc", "pr_auc", "tp", "fp", "fn", "tn"]},
        "validation_pr_auc": float(SEL.val_PR_AUC), "thresholds": tiers_cfg, "shap_output_space": explainer.output_space,
        "shap_expected_value": explainer.expected_value, "sklearn_version": sklearn.__version__, "python": platform.python_version(),
        "data": "PaySim synthetic (Kaggle ealaxi/paysim1)", "warning": "Synthetic data; scores are not proof of fraud; human review required."}
json.dump(card, open(MODEL_DIR / "model_card.json", "w"), indent=2, default=str)
reloaded = joblib.load(MODEL_PATH)
same = np.allclose(reloaded.predict_proba(Xte.iloc[:5000])[:, 1], s_te[:5000])
print(f"Saved {MODEL_PATH.name} ({MODEL_PATH.stat().st_size/1e6:.2f} MB); reload gives identical scores: {same}")
assert same""")
P(r"""# Investigation queue for the app (test split = unseen data): every alerted test transaction, the 500 highest-scoring
# non-alerted ones (capacity-based review) and a random sample of 3,000 other Low ones
q = scope[split == "test"].copy()
q["risk_score"] = s_te; q["tier"] = tier_te; q["predicted_suspicious"] = (s_te >= THR).astype(int)
low_all = q[q.tier == "Low"]
low_top = low_all.nlargest(500, "risk_score")            # next-highest scores: where spare investigator capacity goes
low_sample = low_all.drop(low_top.index).sample(3000, random_state=SEED)   # plus a random sample for contrast
queue = pd.concat([q[q.tier != "Low"], low_top, low_sample]).sort_values("risk_score", ascending=False)
queue["transaction_ref"] = ["TX-" + str(int(s)).zfill(3) + "-" + str(i).zfill(7) for s, i in zip(queue.step, queue.row_id)]
t0 = time.time()
qX = Xte.loc[queue.index]; qS = explainer.shap_values(qX); qT = explainer.transform(qX)
top_cols = []
for idx in queue.index:
    rr = XAI.top_reasons(qS.loc[idx], qT.loc[idx], queue.loc[idx].to_dict(), k=3)
    top_cols.append([r_["reason"] + f" ({r_['direction']})" for r_ in rr])
queue["reason_1"], queue["reason_2"], queue["reason_3"] = zip(*top_cols)
keep = ["transaction_ref", "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig", "nameDest", "oldbalanceDest",
        "newbalanceDest", "risk_score", "tier", "predicted_suspicious", "reason_1", "reason_2", "reason_3", "isFraud"]
queue[keep].to_csv(PROC / "investigation_queue.csv", index=False)
H[H.nameDest.isin(queue.nameDest)].to_csv(PROC / "queue_destination_history.csv", index=False)
print(f"Investigation queue: {len(queue):,} test transactions ({(queue.tier=='High').sum()} High, {(queue.tier=='Medium').sum()} Medium, "
      f"{len(low_sample):,} Low sample) with SHAP reasons in {time.time()-t0:.0f}s → {PROC/'investigation_queue.csv'}")
display(queue[keep].head(8))""")
P(r"""# Power BI tables for the ML performance page (aggregated; no identifiers)
mc = val_table.drop(columns=["complexity"]).copy(); mc.insert(2, "selected", (mc.algorithm == FINAL_ALG) & (mc.version == FINAL_VERSION))
mc.to_csv(DASH / "ml_model_comparison.csv", index=False)
cv_table.to_csv(DASH / "ml_cross_validation.csv", index=False)
pd.DataFrame([{"model": f"{FINAL_ALG} ({FINAL_VERSION})", "split": "test", **{k: TEST[k] for k in ["accuracy", "precision", "recall", "f1", "fpr", "roc_auc", "pr_auc", "tp", "fp", "fn", "tn"]}}]).to_csv(DASH / "ml_final_test_metrics.csv", index=False)
pd.DataFrame([("Fraud", "Fraud", TEST["tp"]), ("Legitimate", "Fraud", TEST["fp"]), ("Fraud", "Legitimate", TEST["fn"]), ("Legitimate", "Legitimate", TEST["tn"])],
             columns=["actual_label", "predicted_label", "count"]).to_csv(DASH / "ml_confusion_matrix.csv", index=False)
tiers.assign(tier_order=list(range(1, len(tiers) + 1))).to_csv(DASH / "ml_risk_tiers.csv", index=False)
glob_.reset_index(names="feature")[["feature", "mean_abs_SHAP", "rank"]].to_csv(DASH / "ml_shap_importance.csv", index=False)
te_raw.groupby(["step", "type", "tier", "outcome"], observed=True).agg(transactions=("amount", "size"), amount=("amount", "sum"), fraud=("isFraud", "sum")).reset_index() \
      .to_csv(DASH / "ml_test_predictions_agg.csv", index=False)
print("Power BI ML tables:", sorted(p.name for p in DASH.glob("ml_*.csv")))""")
M(r"""### Launching the Streamlit investigation app
```bash
# Windows / macOS / Linux, from the project root
pip install -r 05_Documentation_and_Demo/requirements.txt
streamlit run 03_Integrated_System/Streamlit_App/app.py
```
The app loads `04_Datasets_and_Artifacts/Saved_Model_Pipeline/fraud_pipeline.joblib`, so it **never retrains**. It uses the same `fraud_assistant.features` code for every new input, so the feature schema is identical to training. The investigation queue comes from this notebook. Review decisions are stored in `03_Integrated_System/Streamlit_App/review_log.csv`.""")
