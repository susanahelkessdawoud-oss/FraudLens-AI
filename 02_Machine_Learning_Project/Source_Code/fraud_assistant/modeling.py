"""Model pipelines, metrics and risk tiers (scikit-learn). Every learned step is fitted on training data only."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score, accuracy_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

SEED = 42
ALGORITHMS = ["Logistic Regression", "Random Forest", "Hist Gradient Boosting"]


class AmountTypeZScore(BaseEstimator, TransformerMixin):
    """Amount-anomaly feature: z-score of log(1+amount) within the transaction type.
    Means and standard deviations are LEARNED ON THE TRAINING DATA ONLY (fit)."""

    def fit(self, X, y=None):
        la = np.log1p(X["amount"].astype(float))
        self.stats_ = {int(k): (float(v.mean()), float(v.std() or 1.0)) for k, v in la.groupby(X["is_transfer"])}
        self.feature_names_in_ = np.array(list(X.columns))
        return self

    def transform(self, X):
        X = X.copy()
        la = np.log1p(X["amount"].astype(float))
        mu = X["is_transfer"].map(lambda k: self.stats_.get(int(k), (0.0, 1.0))[0]).astype(float)
        sd = X["is_transfer"].map(lambda k: self.stats_.get(int(k), (0.0, 1.0))[1]).astype(float)
        X["amount_type_zscore"] = (la - mu) / sd
        return X

    def get_feature_names_out(self, input_features=None):
        return np.array(list(self.feature_names_in_) + ["amount_type_zscore"])


def _signed_log(x):
    return np.sign(x) * np.log1p(np.abs(x))


def make_pipeline(algorithm: str, params: dict | None = None, use_new_features: bool = True) -> Pipeline:
    """Same preprocessing for every algorithm (fair comparison); the linear model additionally gets a
    signed-log transform + standardisation because it is sensitive to heavy tails and scale."""
    params = dict(params or {})
    # use_new_features=False -> pass X[BASE_FEATURES] and skip the learned amount-anomaly feature
    steps = ([("amount_zscore", AmountTypeZScore())] if use_new_features else []) + \
            [("impute", SimpleImputer(strategy="median"))]
    if algorithm == "Logistic Regression":
        steps += [("signed_log", FunctionTransformer(_signed_log, feature_names_out="one-to-one")),
                  ("scale", StandardScaler())]
        est = LogisticRegression(class_weight="balanced", max_iter=2000, random_state=SEED)
    elif algorithm == "Random Forest":
        est = RandomForestClassifier(class_weight="balanced", n_jobs=-1, random_state=SEED)
    elif algorithm == "Hist Gradient Boosting":
        est = HistGradientBoostingClassifier(class_weight="balanced", random_state=SEED)
    else:
        raise ValueError(algorithm)
    est.set_params(**params)
    pipe = Pipeline(steps + [("model", est)])
    pipe.set_output(transform="pandas")
    return pipe


def model_complexity(pipe: Pipeline) -> str:
    m = pipe.named_steps["model"]
    if isinstance(m, LogisticRegression):
        return f"{m.coef_.size + 1} coefficients"
    if isinstance(m, RandomForestClassifier):
        nodes = sum(t.tree_.node_count for t in m.estimators_)
        return f"{len(m.estimators_)} trees, {nodes:,} nodes, max depth {max(t.tree_.max_depth for t in m.estimators_)}"
    if isinstance(m, HistGradientBoostingClassifier):
        nodes = sum(len(p.nodes) for it in m._predictors for p in it)
        return f"{m.n_iter_} boosting iterations, {nodes:,} nodes"
    return "-"


def best_f1_threshold(y, score) -> float:
    """Threshold maximising F1 (chosen on VALIDATION data)."""
    order = np.argsort(-score)
    s, yy = score[order], np.asarray(y)[order]
    tp = np.cumsum(yy); fp = np.cumsum(1 - yy); P = yy.sum()
    prec = tp / (tp + fp); rec = tp / P
    f1 = np.where(prec + rec > 0, 2 * prec * rec / (prec + rec), 0)
    # only consider positions where the score changes (a threshold must separate distinct scores)
    last = np.r_[s[1:] != s[:-1], True]
    i = np.argmax(np.where(last, f1, -1))
    return float(s[i])


def threshold_for_recall(y, score, target_recall) -> float:
    """Highest threshold whose recall on (validation) data is >= target_recall."""
    pos = np.sort(np.asarray(score)[np.asarray(y) == 1])[::-1]
    k = int(np.ceil(target_recall * len(pos))) - 1
    return float(pos[max(k, 0)])


def threshold_for_precision(y, score, target_precision) -> float:
    """Lowest threshold whose precision on (validation) data is >= target_precision."""
    order = np.argsort(-score); s, yy = score[order], np.asarray(y)[order]
    tp = np.cumsum(yy); prec = tp / np.arange(1, len(yy) + 1)
    last = np.r_[s[1:] != s[:-1], True]
    ok = np.where((prec >= target_precision) & last)[0]
    return float(s[ok.max()]) if len(ok) else float(s[0])


def threshold_for_band_lift(y, score, upper, min_lift=2.0, min_frauds=1) -> float:
    """Lowest threshold t such that the band [t, upper) on (validation) data still has a fraud rate of at least
    min_lift x the overall prevalence AND contains at least `min_frauds` frauds, i.e. transactions in the band are at
    least `min_lift` times more likely to be fraud than an average transaction, on enough evidence.
    Returns `upper` if no such band exists (the Medium tier is then not used)."""
    y = np.asarray(y); score = np.asarray(score)
    m = score < upper
    s, yy = score[m], y[m]
    order = np.argsort(-s); s, yy = s[order], yy[order]
    n = np.arange(1, len(s) + 1); f = np.cumsum(yy)
    last = np.r_[s[1:] != s[:-1], True]
    ok = np.where((f / n >= min_lift * y.mean()) & (f >= max(min_frauds, 1)) & last)[0]
    return float(s[ok.max()]) if len(ok) else float(upper)


def metrics(y, score, thr) -> dict:
    y = np.asarray(y); pred = (score >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"threshold": float(thr), "accuracy": accuracy_score(y, pred), "precision": precision_score(y, pred, zero_division=0),
            "recall": recall_score(y, pred), "f1": f1_score(y, pred), "fpr": fp / (fp + tn),
            "roc_auc": roc_auc_score(y, score), "pr_auc": average_precision_score(y, score),
            "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn)}


def assign_tier(score, t_high, t_medium):
    """High if score >= t_high; Medium if t_medium <= score < t_high; Low otherwise.
    When the Medium tier is not used, pass t_medium = t_high (then only High and Low are produced)."""
    score = np.asarray(score)
    return np.where(score >= t_high, "High", np.where(score >= t_medium, "Medium", "Low"))
