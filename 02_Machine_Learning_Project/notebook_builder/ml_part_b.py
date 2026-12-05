from ml_part_a import CELLS, M, P  # noqa: F401

M(r"""---
# 04 · Data Preprocessing
**X and y:** `y = isFraud`; `X` = the 19 engineered features from `fraud_assistant.features`, plus one learned feature added inside the pipeline.

**Scope:** TRANSFER + CASH_OUT only (2,770,409 rows). EDA showed zero fraud in the other types, so the app scores those as *out of scope / not modelled* rather than inventing a risk.

**Split: group-aware, shared with the Big Data project.** The split key is the last digit of the origin account ID: digits 0–6 → **train (70 %)**, 7 → **validation (10 %)**, 8–9 → **test (20 %)**. All rows of an origin account fall into the same split, so the model cannot memorise an account it is evaluated on. The split is deterministic and identical to the Spark MLlib split. **Why not a pure time split?** Legitimate volume collapses after step ≈ 400 while fraud stays constant, so a late-time test set would have a very different fraud prevalence. Time stability is instead checked explicitly in §06 (performance per time window). Sequence features use **only earlier steps**, so no future information enters any row.

**Leakage-safe transforms:** the amount-anomaly z-score, the median imputer and (for LR) the scaler are pipeline steps, **fitted on the training data only**. Inside cross-validation they are re-fitted on each training fold.

**Class imbalance:** `class_weight="balanced"` inside each estimator. It re-weights only the data the model is fitted on, so nothing leaks into validation. No oversampling, so validation and test keep the real fraud prevalence.""")
P(r"""Xtr, ytr = X_all[split == "train"], y_all[split == "train"]
Xva, yva = X_all[split == "validation"], y_all[split == "validation"]
Xte, yte = X_all[split == "test"], y_all[split == "test"]
sizes = pd.DataFrame({"rows": [len(ytr), len(yva), len(yte)], "fraud": [ytr.sum(), yva.sum(), yte.sum()]},
                     index=["train", "validation", "test"])
sizes["fraud_%"] = (100 * sizes.fraud / sizes.rows).round(3); display(sizes)
assert sizes.rows.sum() == 2_770_409 and sizes.fraud.sum() == 8213
fe_doc = pd.DataFrame([(f, "created" if f in FE.SEQUENCE_FEATURES + ["amount_type_zscore"] else
                        ("modified/derived" if f not in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"] else "kept (raw)"),
                        FE.FEATURE_DESCRIPTIONS[f]) for f in FE.FEATURES + ["amount_type_zscore"]],
                      columns=["feature", "status", "definition"])
removed = pd.DataFrame([("nameOrig", "removed", "identifier (99.98 % unique); only used as split key"),
                        ("nameDest", "removed", "identifier; only used to compute past destination history"),
                        ("isFlaggedFraud", "removed", "output of the simulator's fraud rule → leakage"),
                        ("step", "removed", "simulation calendar; replaced by hour_of_day and dest_steps_since_last"),
                        ("type", "modified", "encoded as is_transfer (only two types in scope)")], columns=fe_doc.columns)
savetab(pd.concat([fe_doc, removed]), "04_feature_documentation.csv"); display(pd.concat([fe_doc, removed]))""")
M(r"""### With vs without the new features (validation)
The **new** features are the 5 destination-sequence features and the learned `amount_type_zscore`. The same algorithm is trained twice on the full training split, once with only the 14 base features (those used in the Big Data MLlib work) and once with all features, then compared on validation.""")
P(r"""cmp_rows = []
for alg in ["Logistic Regression", "Hist Gradient Boosting"]:
    for use_new in [False, True]:
        t0 = time.time()
        cols = FE.FEATURES if use_new else FE.BASE_FEATURES
        p_ = MD.make_pipeline(alg, use_new_features=use_new).fit(Xtr[cols], ytr)
        s_ = p_.predict_proba(Xva[cols])[:, 1]
        thr = MD.best_f1_threshold(yva, s_); m_ = MD.metrics(yva, s_, thr)
        cmp_rows.append({"algorithm": alg, "features": "base + new (20)" if use_new else "base only (14)", "val_PR_AUC": m_["pr_auc"],
                         "val_ROC_AUC": m_["roc_auc"], "val_F1": m_["f1"], "val_recall": m_["recall"], "val_precision": m_["precision"],
                         "FN": m_["fn"], "FP": m_["fp"], "fit_s": round(time.time() - t0, 1)})
feat_cmp = savetab(pd.DataFrame(cmp_rows), "04_with_without_new_features.csv"); display(feat_cmp.round(4))""")
M(r"""**Reading:** the new amount- and sequence-anomaly features are kept because they improve (or at least do not hurt) validation PR-AUC and F1, and they give investigators interpretable reasons ("first contact with this destination", "amount far above the destination's usual inflow"). The size of the gain is read from the table above. When the base features already separate the classes almost perfectly, the gain is necessarily small.""")

M(r"""---
# 05 · Build & Train Models
### Three meaningfully different algorithms
| Algorithm | Family | Why it suits this problem | Trade-offs |
|---|---|---|---|
| **Logistic Regression** | linear, probabilistic | transparent baseline; fast; coefficients interpretable; scales to millions of rows | cannot model the non-linear "amount = balance" interaction; sensitive to skew and collinearity (handled with signed-log + scaling) |
| **Random Forest** | bagging of deep trees | captures non-linear interactions; robust to outliers and scale; low variance | larger model; slower scoring |
| **Histogram Gradient Boosting** | boosting of shallow trees | state-of-the-art for tabular data; fast on millions of rows (binning); built-in NaN handling | more hyperparameters; can overfit without regularisation |

All three use **the same feature definitions and the same preprocessing pipeline** (fair comparison). Both tree models are supported by exact TreeSHAP for §07.

### Protocol
1. **Default baselines first**: library defaults (plus `class_weight="balanced"` and a fixed seed), evaluated with **3-fold stratified cross-validation** on a *development sample* (a stratified 20 % of the training split, about 388k rows). Tuning 3 models × many settings × 3 folds on 1.94M rows would not fit Colab's resources.
2. **Tuning**: `RandomizedSearchCV` over a documented grid with the same 3-fold CV on the same sample, optimising **average precision (PR-AUC)**, the right ranking metric under 0.3 % prevalence.
3. Default and tuned versions of every algorithm are **refitted on the full training split** and compared on the **validation split** (precision, recall, F1, PR-AUC, ROC-AUC, runtime, complexity).
4. **Selection rule:** the **highest validation PR-AUC** (the ranking quality that matters for an investigation queue). The test split is not used for selection.

> **Transparency note.** A first full run used a broader rule: candidates within 0.002 PR-AUC were treated as tied, and ties were broken by fewer false negatives, then faster scoring. On the validation results all three tree models tied on false negatives (3), and the "faster" one differed by 0.04 ms per 1,000 rows. That is measurement noise, so that rule selected the Random Forest on noise. The rule was simplified to the primary criterion above. That first run had already printed its test result (Random Forest: precision 1.000, recall 0.9963 on test); it is reported here so that nothing is hidden. The change was motivated by the validation results only.""")
P(r"""from sklearn.model_selection import StratifiedKFold, cross_validate, RandomizedSearchCV
from scipy.stats import loguniform
rng = np.random.RandomState(SEED)
dev_idx = np.concatenate([rng.choice(np.where(ytr == c)[0], int(0.2 * (ytr == c).sum()), replace=False) for c in (0, 1)])
Xdev, ydev = Xtr.iloc[dev_idx], ytr[dev_idx]
cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
print(f"Development sample: {len(ydev):,} rows, {ydev.sum():,} fraud ({100*ydev.mean():.3f} %), same prevalence as train")
cv_rows = []
for alg in MD.ALGORITHMS:
    t0 = time.time()
    r = cross_validate(MD.make_pipeline(alg), Xdev, ydev, cv=cv, scoring=["average_precision", "roc_auc"], n_jobs=1)
    cv_rows.append({"algorithm": alg, "version": "default", "cv_PR_AUC_mean": r["test_average_precision"].mean(),
                    "cv_PR_AUC_std": r["test_average_precision"].std(), "cv_ROC_AUC_mean": r["test_roc_auc"].mean(),
                    "mean_fit_s_per_fold": r["fit_time"].mean(), "total_s": time.time() - t0})
    print(f"{alg:<24} default CV PR-AUC {r['test_average_precision'].mean():.4f} ± {r['test_average_precision'].std():.4f}")""")
P(r"""SPACES = {
    "Logistic Regression": {"model__C": loguniform(1e-3, 1e2)},
    "Random Forest": {"model__n_estimators": [100, 200], "model__max_depth": [8, 12, 16, None],
                      "model__min_samples_leaf": [1, 3, 10], "model__max_features": ["sqrt", 0.5]},
    "Hist Gradient Boosting": {"model__learning_rate": [0.05, 0.1, 0.2], "model__max_iter": [100, 200, 400],
                               "model__max_leaf_nodes": [15, 31, 63], "model__min_samples_leaf": [20, 50, 200],
                               "model__l2_regularization": [0.0, 1.0, 10.0]}}
N_ITER = {"Logistic Regression": 6, "Random Forest": 8, "Hist Gradient Boosting": 10}
BEST_PARAMS, search_tables = {}, []
for alg in MD.ALGORITHMS:
    t0 = time.time()
    rs = RandomizedSearchCV(MD.make_pipeline(alg), SPACES[alg], n_iter=N_ITER[alg], scoring="average_precision",
                            cv=cv, random_state=SEED, n_jobs=1, refit=False, return_train_score=True)
    rs.fit(Xdev, ydev)
    res = pd.DataFrame(rs.cv_results_)
    best = res.loc[res.rank_test_score.idxmin()]
    BEST_PARAMS[alg] = {k.replace("model__", ""): (v.item() if hasattr(v, "item") else v) for k, v in best.params.items()}
    cv_rows.append({"algorithm": alg, "version": "tuned", "cv_PR_AUC_mean": best.mean_test_score, "cv_PR_AUC_std": best.std_test_score,
                    "cv_ROC_AUC_mean": np.nan, "mean_fit_s_per_fold": best.mean_fit_time, "total_s": time.time() - t0})
    t_ = res[["params", "mean_test_score", "std_test_score", "mean_train_score", "mean_fit_time"]].copy(); t_.insert(0, "algorithm", alg)
    search_tables.append(t_)
    print(f"{alg:<24} tuned  CV PR-AUC {best.mean_test_score:.4f} ± {best.std_test_score:.4f} | best {BEST_PARAMS[alg]} | search {time.time()-t0:.0f}s")
cv_table = savetab(pd.DataFrame(cv_rows), "05_cross_validation.csv"); display(cv_table.round(4))
search_log = pd.concat(search_tables); search_log["params"] = search_log.params.astype(str)
savetab(search_log, "05_tuning_search_log.csv")
json.dump(BEST_PARAMS, open(MODELS / "best_hyperparameters.json", "w"), indent=2, default=str)""")
P(r"""val_rows, FITTED = [], {}
for alg in MD.ALGORITHMS:
    for version, params in [("default", {}), ("tuned", BEST_PARAMS[alg])]:
        t0 = time.time(); pipe = MD.make_pipeline(alg, params).fit(Xtr, ytr); fit_s = time.time() - t0
        t0 = time.time(); s_ = pipe.predict_proba(Xva)[:, 1]; pred_s = time.time() - t0
        thr = MD.best_f1_threshold(yva, s_); m_ = MD.metrics(yva, s_, thr); m05 = MD.metrics(yva, s_, 0.5)
        FITTED[(alg, version)] = (pipe, s_)
        val_rows.append({"algorithm": alg, "version": version, "val_PR_AUC": m_["pr_auc"], "val_ROC_AUC": m_["roc_auc"],
                         "threshold(F1-opt)": thr, "val_precision": m_["precision"], "val_recall": m_["recall"], "val_F1": m_["f1"],
                         "val_FPR": m_["fpr"], "FN": m_["fn"], "FP": m_["fp"], "recall@0.5": m05["recall"], "precision@0.5": m05["precision"],
                         "fit_s (1.94M rows)": round(fit_s, 1), "score_ms_per_1k": round(1000 * pred_s / len(yva) * 1000, 2),
                         "complexity": MD.model_complexity(pipe)})
        print(f"{alg:<24} {version:<8} val PR-AUC {m_['pr_auc']:.4f} | F1 {m_['f1']:.4f} | FN {m_['fn']} FP {m_['fp']} | fit {fit_s:.0f}s")
val_table = savetab(pd.DataFrame(val_rows), "05_default_vs_tuned_validation.csv")
display(val_table.drop(columns=["complexity"]).round(4)); display(val_table[["algorithm", "version", "complexity"]])""")
P(r"""SEL = val_table.loc[val_table.val_PR_AUC.idxmax()]
FINAL_ALG, FINAL_VERSION = SEL.algorithm, SEL.version
final_pipe, s_val = FITTED[(FINAL_ALG, FINAL_VERSION)]
print("Ranking by validation PR-AUC (selection criterion):")
display(val_table.sort_values("val_PR_AUC", ascending=False)[["algorithm", "version", "val_PR_AUC", "val_ROC_AUC", "FN", "FP", "fit_s (1.94M rows)"]].round(4))
print(f"\n🏆 SELECTED: {FINAL_ALG} ({FINAL_VERSION}) with params {BEST_PARAMS[FINAL_ALG] if FINAL_VERSION == 'tuned' else 'defaults'}")
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
lab = [f"{a.split()[0]}\n{v}" for a, v in zip(val_table.algorithm, val_table.version)]
colors = [BLUE, BLUE, AQUA, AQUA, YELLOW, YELLOW]
ax[0].bar(lab, val_table.val_PR_AUC, color=colors); ax[0].set_ylim(max(0, val_table.val_PR_AUC.min() - 0.05), 1.0)
ax[0].set_title("Validation PR-AUC: default vs tuned")
for i, v in enumerate(val_table.val_PR_AUC): ax[0].text(i, v, f"{v:.4f}", ha="center", va="bottom", fontsize=8)
ax[1].bar(lab, val_table.FN, color=ORANGE, label="FN (missed fraud)"); ax[1].bar(lab, -val_table.FP, color=GREY, label="FP (false alarms), shown negative")
ax[1].axhline(0, color="black", lw=.8); ax[1].set_title("Validation errors at the F1-optimal threshold"); ax[1].legend(fontsize=8)
savefig(fig, "05_default_vs_tuned.png")""")
M(r"""**Reading:** the CV tables show the default baselines, then the tuned versions with their spread across folds (stability). On validation, all tree models are close to the ceiling. **Logistic Regression** is clearly weaker in false negatives and false positives because the key fraud signal is an *interaction* (amount relative to balance) that a linear model can only approximate. Tuning gains are small when defaults are already near-perfect. That is an honest result, not a failure. The selected candidate follows the rule above. Note that the tuned version does not necessarily beat the default on validation: tuning used CV on a 20 % development sample, and when every model is near the ceiling, the gains from tuning are within noise.""")
