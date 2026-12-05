"""Explainable AI: exact SHAP values for the tree models (path-dependent TreeSHAP).

Implements Algorithm 2 of Lundberg, Erion & Lee, "Consistent Individualized Feature Attribution for Tree
Ensembles" (2018), the same algorithm used by shap.TreeExplainer(feature_perturbation="tree_path_dependent").
It is self-contained (no compiled dependency), so the Streamlit app runs anywhere. When the official `shap`
package is installed, `explain_with_official_shap` lets the notebook cross-check the values.

Correctness is verified in tests: (1) local accuracy: base value + sum(SHAP) equals the model's own output
for every explained row; (2) exact agreement with brute-force Shapley values computed by enumerating all
feature subsets of the same value function.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier


class _Tree:
    __slots__ = ("left", "right", "feature", "threshold", "value", "cover")

    def __init__(self, left, right, feature, threshold, value, cover):
        self.left, self.right, self.feature = list(map(int, left)), list(map(int, right)), list(map(int, feature))
        self.threshold, self.value, self.cover = list(map(float, threshold)), list(map(float, value)), list(map(float, cover))


def _trees_from_model(model):
    """Returns (trees, scale, base_offset, output_space)."""
    if isinstance(model, RandomForestClassifier):
        trees = []
        for est in model.estimators_:
            t = est.tree_
            val = t.value[:, 0, 1] / np.maximum(t.value[:, 0, :].sum(axis=1), 1e-300)  # P(fraud) at each node
            trees.append(_Tree(t.children_left, t.children_right, t.feature, t.threshold, val, t.weighted_n_node_samples))
        return trees, 1.0 / len(trees), 0.0, "probability (average of trees)"
    if isinstance(model, HistGradientBoostingClassifier):
        trees = []
        for it in model._predictors:
            n = it[0].nodes
            leaf = n["is_leaf"].astype(bool)
            left = np.where(leaf, -1, n["left"].astype(np.int64)); right = np.where(leaf, -1, n["right"].astype(np.int64))
            feat = np.where(leaf, -2, n["feature_idx"].astype(np.int64))
            trees.append(_Tree(left, right, feat, n["num_threshold"], n["value"], n["count"]))
        return trees, 1.0, float(np.ravel(model._baseline_prediction)[0]), "log-odds (raw score)"
    raise TypeError("TreeSHAP supports RandomForestClassifier and HistGradientBoostingClassifier")


def _tree_shap(tree: _Tree, x, phi):
    """Path-dependent TreeSHAP for one tree and one instance; adds into phi."""
    L, R, F, T, V, C = tree.left, tree.right, tree.feature, tree.threshold, tree.value, tree.cover

    def extend(path, pz, po, pi):
        depth = len(path)
        path.append([pi, pz, po, 1.0 if depth == 0 else 0.0])
        for i in range(depth - 1, -1, -1):
            path[i + 1][3] += po * path[i][3] * (i + 1) / (depth + 1)
            path[i][3] = pz * path[i][3] * (depth - i) / (depth + 1)

    def unwind(path, idx):
        depth = len(path) - 1
        po, pz = path[idx][2], path[idx][1]
        nxt = path[depth][3]
        for i in range(depth - 1, -1, -1):
            if po != 0:
                tmp = path[i][3]
                path[i][3] = nxt * (depth + 1) / ((i + 1) * po)
                nxt = tmp - path[i][3] * pz * (depth - i) / (depth + 1)
            else:
                path[i][3] = path[i][3] * (depth + 1) / (pz * (depth - i))
        for i in range(idx, depth):
            path[i][0], path[i][1], path[i][2] = path[i + 1][0], path[i + 1][1], path[i + 1][2]
        path.pop()

    def unwound_sum(path, idx):
        depth = len(path) - 1
        po, pz = path[idx][2], path[idx][1]
        nxt = path[depth][3]; total = 0.0
        for i in range(depth - 1, -1, -1):
            if po != 0:
                tmp = nxt * (depth + 1) / ((i + 1) * po)
                total += tmp
                nxt = path[i][3] - tmp * pz * (depth - i) / (depth + 1)
            else:
                total += (path[i][3] / pz) / ((depth - i) / (depth + 1))
        return total

    def recurse(node, path, pz, po, pi):
        path = [p[:] for p in path]
        extend(path, pz, po, pi)
        if L[node] < 0:                                   # leaf
            v = V[node]
            for i in range(1, len(path)):
                w = unwound_sum(path, i)
                phi[path[i][0]] += w * (path[i][2] - path[i][1]) * v
            return
        f = F[node]
        hot, cold = (L[node], R[node]) if x[f] <= T[node] else (R[node], L[node])
        iz = io = 1.0
        for k in range(1, len(path)):
            if path[k][0] == f:
                iz, io = path[k][1], path[k][2]
                unwind(path, k)
                break
        recurse(hot, path, iz * C[hot] / C[node], io, f)
        recurse(cold, path, iz * C[cold] / C[node], 0.0, f)

    recurse(0, [], 1.0, 1.0, -1)


def _expected_value(tree: _Tree):
    L, R, V, C = tree.left, tree.right, tree.value, tree.cover
    total, stack = 0.0, [0]
    while stack:
        n = stack.pop()
        if L[n] < 0:
            total += V[n] * C[n] / C[0]
        else:
            stack += [L[n], R[n]]
    return total


class TreeExplainer:
    """SHAP explainer for the FINAL ESTIMATOR of a fitted pipeline (explains the model's transformed inputs)."""

    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.model = pipeline.named_steps["model"]
        self.preprocess = pipeline[:-1]
        self.trees, self.scale, self.offset, self.output_space = _trees_from_model(self.model)
        self.expected_value = self.offset + self.scale * sum(_expected_value(t) for t in self.trees)

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        return self.preprocess.transform(X)

    def model_output(self, Xt: pd.DataFrame) -> np.ndarray:
        if self.output_space.startswith("log-odds"):
            return np.ravel(self.model.decision_function(Xt))
        return self.model.predict_proba(Xt)[:, 1]

    def shap_values(self, X: pd.DataFrame, already_transformed: bool = False) -> pd.DataFrame:
        Xt = X if already_transformed else self.transform(X)
        vals = Xt.values.astype(float)
        out = np.zeros_like(vals)
        for r in range(vals.shape[0]):
            phi = np.zeros(vals.shape[1])
            x = vals[r].tolist()
            for t in self.trees:
                _tree_shap(t, x, phi)
            out[r] = phi * self.scale
        return pd.DataFrame(out, index=Xt.index, columns=Xt.columns)


def explain_with_official_shap(explainer: TreeExplainer, Xt: pd.DataFrame):
    """Cross-check with the official shap package (if installed). Returns SHAP values or None."""
    try:
        import shap
    except ImportError:
        return None
    e = shap.TreeExplainer(explainer.model, feature_perturbation="tree_path_dependent")
    sv = e.shap_values(Xt.values, check_additivity=False)
    if isinstance(sv, list):
        sv = sv[1]
    sv = np.asarray(sv)
    if sv.ndim == 3:
        sv = sv[:, :, 1]
    return pd.DataFrame(sv, index=Xt.index, columns=Xt.columns)


# --------------------------------------------------------------------------- plain-language reasons
REASON_TEMPLATES = {
    "amount_to_orig_balance": ("The amount is {v:.2f}× the origin's balance before the transaction "
                               "(≈1 means the whole balance was moved)"),
    "error_balance_orig": "Origin balance change does not match the amount by {v:,.0f} (0 = balances explain the amount)",
    "orig_balance_diff": "{v:,.0f} left the origin account",
    "orig_emptied": "The origin account was {txt}",
    "oldbalanceOrg": "Origin balance before: {v:,.0f}",
    "newbalanceOrig": "Origin balance after: {v:,.0f}",
    "dest_zero_both": "Destination balance {txt}",
    "dest_is_new": "The destination account {txt}",
    "dest_prior_txn_count": "Destination received {v:,.0f} transactions in earlier steps",
    "dest_steps_since_last": "Destination's previous incoming transaction: {txt}",
    "dest_prior_amount_mean": "Destination's usual incoming amount: {v:,.0f}",
    "amount_to_dest_prior_mean": "Amount is {v:,.1f}× the destination's usual incoming amount",
    "amount_type_zscore": "Amount anomaly: {v:+.2f} standard deviations from typical {ttype} amounts",
    "amount": "Amount {v:,.2f}",
    "hour_of_day": "Simulated hour of day {v:.0f}",
    "is_transfer": "Transaction type is {ttype}",
    "error_balance_dest": "Destination balance change differs from the amount by {v:,.0f}",
    "dest_balance_diff": "Destination balance changed by {v:,.0f}",
    "oldbalanceDest": "Destination balance before: {v:,.0f}",
    "newbalanceDest": "Destination balance after: {v:,.0f}",
}


def reason_text(feature: str, value: float, raw_row: dict | None = None) -> str:
    ttype = "TRANSFER" if (raw_row or {}).get("type", "TRANSFER") == "TRANSFER" else "CASH_OUT"
    txt = ""
    if feature == "orig_emptied":
        txt = "left at 0 after the transaction" if value >= 0.5 else "not emptied"
    elif feature == "dest_zero_both":
        txt = "stayed at 0 before and after although money was sent" if value >= 0.5 else "changed normally"
    elif feature == "dest_is_new":
        txt = "had never received money before (first contact)" if value >= 0.5 else "had received money before"
    elif feature == "dest_steps_since_last":
        txt = "never (new destination)" if value >= 9999 else f"{value:.0f} steps (hours) earlier"
    elif feature == "error_balance_orig":
        if abs(value) < 0.5:
            return "The origin's balances account exactly for the amount (no mismatch)"
        return f"The origin's balance change differs from the amount by {value:,.0f}"
    elif feature == "amount_to_orig_balance":
        old = (raw_row or {}).get("oldbalanceOrg")
        if old is not None and float(old) == 0:
            return "The origin account showed a balance of 0 before the transaction"
        if 0.98 <= value <= 1.02:
            return "The amount equals the whole origin balance (account drained)"
    tpl = REASON_TEMPLATES.get(feature, feature + " = {v}")
    return tpl.format(v=value, txt=txt, ttype=ttype)


def top_reasons(shap_row: pd.Series, feature_row: pd.Series, raw_row: dict | None = None, k: int = 5):
    """Top-k contributions with direction, value and plain-language text."""
    order = shap_row.abs().sort_values(ascending=False).index[:k]
    out = []
    for f in order:
        s = float(shap_row[f])
        out.append({"feature": f, "value": float(feature_row[f]), "shap": s,
                    "direction": "raises risk" if s > 0 else "lowers risk",
                    "reason": reason_text(f, float(feature_row[f]), raw_row)})
    return out
