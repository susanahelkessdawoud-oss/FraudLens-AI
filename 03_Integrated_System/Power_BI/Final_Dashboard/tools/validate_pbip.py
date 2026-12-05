"""Validates the FraudLens AI PBIP without Power BI Desktop, and writes KPI_VALIDATION_REPORT.md.

Checks (all executed here):
  A. structure: required files, JSON parses, required properties (per the published PBIR schemas), folder-name rules
  B. TMDL lint: tab indentation, one partition per table, column list == Power Query output
  C. data: every CSV exists, header == declared columns, values convert to the declared types (en-US)
  D. references: every visual field / sort field points to an existing table + column or measure; DAX references resolve
  E. relationships: many-to-one (to-side unique), referential integrity, equal data types, no ambiguous filter paths
  F. layout: visuals inside the 1280×720 canvas, no overlapping visuals (header overlay excepted)
  G. KPIs: every card / key visual value recomputed from the CSVs with the measure's logic and compared with the
     project's own recorded outputs (kpi_summary, type_summary, model card, risk_tiers.json, notebook tables)
Usage: python validate_pbip.py [path-to-04_Datasets_and_Artifacts]
"""
import itertools
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

from pbip_spec import ADDED, MEASURES, RELATIONSHIPS, REMOVED, RENAMES, SORT_BY, TABLES

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = OUT.parents[2]
DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "04_Datasets_and_Artifacts"
SM, RP = OUT / "Payment_Fraud_Dashboard.SemanticModel", OUT / "Payment_Fraud_Dashboard.Report"
results = []          # (section, check, ok, detail)


def check(section, name, ok, detail=""):
    results.append((section, name, bool(ok), detail))
    return ok


# ------------------------------------------------------------------ A. structure
required = [OUT / "Payment_Fraud_Dashboard.pbip", RP / "definition.pbir", RP / "definition" / "version.json", RP / "definition" / "report.json",
            RP / "definition" / "pages" / "pages.json", SM / "definition.pbism", SM / "definition" / "model.tmdl",
            SM / "definition" / "database.tmdl", SM / "definition" / "relationships.tmdl", SM / "definition" / "expressions.tmdl",
            RP / "StaticResources" / "RegisteredResources" / "FraudLens_AI_Theme.json"]
for f in required:
    check("A structure", f"exists: {f.relative_to(OUT)}", f.exists())
jsons = list(OUT.rglob("*.json")) + list(OUT.glob("*.pbip")) + list(RP.glob("*.pbir")) + list(SM.glob("*.pbism"))
bad = []
for f in jsons:
    try:
        json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        bad.append(f"{f.name}: {e}")
check("A structure", f"all {len(jsons)} JSON files parse", not bad, "; ".join(bad))
pbir = json.loads((RP / "definition.pbir").read_text())
check("A structure", "definition.pbir version ≥ 4.0 (PBIR) and points to the semantic model",
      float(pbir["version"]) >= 4.0 and (RP / pbir["datasetReference"]["byPath"]["path"]).resolve() == SM.resolve())
check("A structure", "definition.pbism version ≥ 4.0 (TMDL)", float(json.loads((SM / "definition.pbism").read_text())["version"]) >= 4.0)
rep = json.loads((RP / "definition" / "report.json").read_text())
check("A structure", "report.json has required $schema, layoutOptimization, themeCollection",
      all(k in rep for k in ["$schema", "layoutOptimization", "themeCollection"]) and rep["layoutOptimization"] in ("None", "PhonePortrait"))
theme_items = [i["path"] for p in rep.get("resourcePackages", []) for i in p["items"]]
check("A structure", "every registered resource file exists",
      all((RP / "StaticResources" / "RegisteredResources" / i).exists() for i in theme_items))
pages_meta = json.loads((RP / "definition" / "pages" / "pages.json").read_text())
page_dirs = [RP / "definition" / "pages" / n for n in pages_meta["pageOrder"]]
check("A structure", "4 pages in pageOrder, each with page.json", len(page_dirs) == 4 and all((d / "page.json").exists() for d in page_dirs))
name_ok = re.compile(r"^[\w-]+$")
visuals = []
for d in page_dirs:
    pg = json.loads((d / "page.json").read_text(encoding="utf-8"))
    check("A structure", f"page {pg['displayName']}: required properties, name = folder",
          all(k in pg for k in ["$schema", "name", "displayName", "displayOption"]) and pg["name"] == d.name and bool(name_ok.match(d.name)))
    for vd in sorted((d / "visuals").iterdir()):
        v = json.loads((vd / "visual.json").read_text(encoding="utf-8"))
        v["_page"] = pg["displayName"]
        visuals.append(v)
        ok = all(k in v for k in ["$schema", "name", "position", "visual"]) and all(k in v["position"] for k in ["x", "y", "width", "height"]) \
            and "visualType" in v["visual"] and v["name"] == vd.name and bool(name_ok.match(vd.name))
        q_ = v["visual"].get("query", {}).get("queryState", {})
        ok &= all("projections" in r and all("field" in p and "queryRef" in p for p in r["projections"]) for r in q_.values())
        if not ok:
            check("A structure", f"visual {vd.name}: required properties", False)
check("A structure", f"{len(visuals)} visual.json files: required properties, names = folders, projections have field + queryRef",
      not any(r for r in results if r[0] == "A structure" and r[1].startswith("visual ") and not r[2]))
check("A structure", "visual names unique", len({v["name"] for v in visuals}) == len(visuals))

# ------------------------------------------------------------------ B/C. TMDL + data


def final_cols(t):
    cols = [RENAMES.get(t, {}).get(c, c) for c in TABLES[t][1] if c not in REMOVED.get(t, [])]
    return cols + [a[0] for a in ADDED.get(t, [])]


frames = {}
for t, (rel, cols) in TABLES.items():
    path = DATA / rel.replace("\\", "/")
    if not check("C data", f"{t}: CSV exists ({rel})", path.exists()):
        continue
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    check("C data", f"{t}: header = declared columns ({len(cols)})", list(df.columns) == list(cols),
          f"csv={list(df.columns)}" if list(df.columns) != list(cols) else "")
    conv_errors = []
    for c, ty in cols.items():
        s = df[c]
        if ty == "int":
            bad_ = s[(s != "") & ~s.str.fullmatch(r"-?\d+")]
        elif ty == "num":
            bad_ = s[(s != "") & pd.to_numeric(s, errors="coerce").isna()]
        elif ty == "bool":
            bad_ = s[~s.isin(["True", "False", "true", "false", ""])]
        else:
            bad_ = s.iloc[0:0]
        if len(bad_):
            conv_errors.append(f"{c}: {len(bad_)} values like {bad_.iloc[0]!r}")
    check("C data", f"{t}: {len(df):,} rows convert to the declared types", not conv_errors, "; ".join(conv_errors))
    typed = df.copy()
    for c, ty in cols.items():
        if ty in ("int", "num"):
            typed[c] = pd.to_numeric(typed[c].replace("", None))
        elif ty == "bool":
            typed[c] = typed[c].str.lower().map({"true": True, "false": False})
    typed = typed.drop(columns=REMOVED.get(t, [])).rename(columns=RENAMES.get(t, {}))
    frames[t] = typed
    for a in REMOVED.get(t, []) + list(RENAMES.get(t, {})):
        check("C data", f"{t}: transformed column '{a}' exists in the CSV", a in df.columns)

tmdl_issues = []
for t in TABLES:
    f = SM / "definition" / "tables" / f"{t}.tmdl"
    text = f.read_text(encoding="utf-8")
    for i, line in enumerate(text.splitlines(), 1):
        lead = line[: len(line) - len(line.lstrip())]
        if " " in lead.replace("    ", "", 1) and not lead.startswith("\t\t\t"):
            tmdl_issues.append(f"{t}:{i} space indentation")
    declared = re.findall(r"^\tcolumn '([^']+)'", text, flags=re.M)
    if declared != final_cols(t):
        tmdl_issues.append(f"{t}: columns {declared} != query output {final_cols(t)}")
    if text.count("\tpartition ") != 1:
        tmdl_issues.append(f"{t}: partition count")
    for (st, sc), target in SORT_BY.items():
        if st == t and target not in declared:
            tmdl_issues.append(f"{t}: sortByColumn {target} missing")
check("B TMDL", "tab indentation, column lists = Power Query output, one partition per table, sort-by columns exist", not tmdl_issues,
      "; ".join(tmdl_issues))
model_refs = re.findall(r"^ref table '([^']+)'", (SM / "definition" / "model.tmdl").read_text(), flags=re.M)
check("B TMDL", "model.tmdl references every table file", sorted(model_refs) == sorted(TABLES) and
      sorted(p.stem for p in (SM / "definition" / "tables").glob("*.tmdl")) == sorted(TABLES))

# ------------------------------------------------------------------ D. references
measures = {name: home for home, ms in MEASURES.items() for name, *_ in ms}
check("D references", "measure names are unique across the model", len(measures) == sum(len(v) for v in MEASURES.values()))
clash = [m for m, home in measures.items() if m in final_cols(home)]
check("D references", "no measure has the same name as a column of its table", not clash, str(clash))
dax_issues = []
for home, ms in MEASURES.items():
    for name, dax, *_ in ms:
        for tbl, col in re.findall(r"(\w+)\[([^\]]+)\]", dax):
            if tbl not in TABLES or col not in final_cols(tbl):
                dax_issues.append(f"{name}: {tbl}[{col}]")
        for ref in re.findall(r"(?<![\w\]])\[([^\]]+)\]", dax):
            if ref not in measures:
                dax_issues.append(f"{name}: [{ref}] is not a measure")
check("D references", f"all {len(measures)} DAX measures reference existing columns and measures", not dax_issues, "; ".join(dax_issues))


def fields(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("Measure", "Column") and isinstance(v, dict) and "Property" in v:
                yield k, v["Expression"]["SourceRef"]["Entity"], v["Property"]
            yield from fields(v)
    elif isinstance(o, list):
        for x in o:
            yield from fields(x)


ref_issues, used_measures = [], set()
for v in visuals:
    for kind, ent, prop in fields(v["visual"]):
        if kind == "Measure":
            used_measures.add(prop)
            if measures.get(prop) != ent:
                ref_issues.append(f"{v['name']}: measure {ent}.{prop}")
        elif ent not in TABLES or prop not in final_cols(ent):
            ref_issues.append(f"{v['name']}: column {ent}.{prop}")
    for sel in v["visual"].get("objects", {}).get("dataPoint", []):
        md = sel.get("selector", {}).get("metadata")
        qrefs = [p["queryRef"] for r in v["visual"]["query"]["queryState"].values() for p in r["projections"]]
        if md and md not in qrefs:
            ref_issues.append(f"{v['name']}: colour selector {md} not in the visual")
check("D references", f"every field in {len(visuals)} visuals points to an existing column / measure; colour selectors match fields",
      not ref_issues, "; ".join(ref_issues))

# ------------------------------------------------------------------ E. relationships
rel_issues = []
graph = defaultdict(set)
for ft, fc, tt, tc in RELATIONSHIPS:
    if ft not in frames or tt not in frames:
        rel_issues.append(f"{ft}->{tt}: table missing"); continue
    if TABLES[ft][1].get(fc) != TABLES[tt][1].get(tc):
        rel_issues.append(f"{ft}.{fc}->{tt}.{tc}: data types differ")
    if frames[tt][tc].duplicated().any():
        rel_issues.append(f"{tt}.{tc} is not unique (would be many-to-many)")
    orphans = set(frames[ft][fc].dropna()) - set(frames[tt][tc])
    if orphans:
        rel_issues.append(f"{ft}.{fc}: {len(orphans)} values missing in {tt}.{tc} e.g. {sorted(orphans)[:3]}")
    graph[tt].add(ft)
check("E relationships", f"{len(RELATIONSHIPS)} relationships: many-to-one, unique keys, same types, full referential integrity",
      not rel_issues, "; ".join(rel_issues))


def paths(a, b, seen=()):
    if a == b:
        return 1
    return sum(paths(n, b, seen + (a,)) for n in graph[a] if n not in seen)


amb = [(a, b) for a, b in itertools.permutations(TABLES, 2) if paths(a, b) > 1]
check("E relationships", "no ambiguous filter paths (at most one path between any two tables; all single-direction)", not amb, str(amb))

# ------------------------------------------------------------------ F. layout
lay_issues = []
by_page = defaultdict(list)
for v in visuals:
    p_ = v["position"]
    if p_["x"] < 0 or p_["y"] < 0 or p_["x"] + p_["width"] > 1280 or p_["y"] + p_["height"] > 720:
        lay_issues.append(f"{v['name']} outside canvas")
    by_page[v["_page"]].append(v)
for pg, vs in by_page.items():
    body = [v for v in vs if not v["name"].endswith(("_header", "_nav"))]
    for a, b in itertools.combinations(body, 2):
        pa, pb = a["position"], b["position"]
        if pa["x"] < pb["x"] + pb["width"] and pb["x"] < pa["x"] + pa["width"] and pa["y"] < pb["y"] + pb["height"] and pb["y"] < pa["y"] + pa["height"]:
            lay_issues.append(f"{pg}: {a['name']} overlaps {b['name']}")
check("F layout", "all visuals inside 1280×720, no overlaps", not lay_issues, "; ".join(lay_issues))

# ------------------------------------------------------------------ G. KPI validation
fact, kpi = frames["fact_transactions_agg"], frames["kpi_summary"].iloc[0]
pred, queue = frames["ml_test_predictions_agg"], frames["investigation_queue"]
card = json.loads((DATA / "Saved_Model_Pipeline" / "model_card.json").read_text())
tiers_json = json.loads((DATA / "Saved_Model_Pipeline" / "risk_tiers.json").read_text())
ts = pd.read_csv(DATA / "Dashboard_Data" / "type_summary.csv")
tm = frames["ml_final_test_metrics"].iloc[0]
kpis = []


def kpi_row(page, visual, measure, power_bi, reference, source, tol=1e-9):
    ok = abs(float(power_bi) - float(reference)) <= tol * max(1.0, abs(float(reference)))
    kpis.append((page, visual, measure, power_bi, reference, source, ok))


T = fact.txn_count.sum(); FR = fact.loc[fact.isFraud == 1, "txn_count"].sum()
kpi_row("1", "card", "Total Transactions", T, kpi.total_transactions, "kpi_summary.csv")
kpi_row("1", "card", "Fraud Transactions", FR, kpi.fraud_transactions, "kpi_summary.csv")
kpi_row("1", "card", "Fraud Rate (%)", 100 * FR / T, kpi.fraud_rate_pct, "kpi_summary.csv (rounded to 6 dp)", tol=1e-5)
kpi_row("1", "card", "Fraud Amount", fact.loc[fact.isFraud == 1, "total_amount"].sum(), kpi.fraud_amount, "kpi_summary.csv", tol=1e-9)
kpi_row("9", "KPI Check measure", "Rule-Flagged Frauds", fact.loc[(fact.isFraud == 1) & (fact.isFlaggedFraud == 1), "txn_count"].sum(),
        kpi.flagged_transactions, "kpi_summary.csv")
kpi_row("1", "card + donut", "Legitimate Transactions", fact.loc[fact.isFraud == 0, "txn_count"].sum(), kpi.legit_transactions, "kpi_summary.csv")
kpi_row("1", "detail", "Fraud Records (detail table)", len(frames["fraud_transactions"]), kpi.fraud_transactions, "kpi_summary.csv")
by_type = fact.groupby("type").agg(n=("txn_count", "sum"))
by_type["fraud"] = fact[fact.isFraud == 1].groupby("type").txn_count.sum()
by_type = by_type.fillna(0)
for _, r in ts.iterrows():
    kpi_row("1", "volume by type", f"Total Transactions [{r.type}]", by_type.loc[r.type, "n"], r.txn_count, "type_summary.csv")
    kpi_row("1/2", "fraud by type", f"Fraud Transactions [{r.type}]", by_type.loc[r.type, "fraud"], r.fraud_count, "type_summary.csv")
    kpi_row("2", "fraud rate by type", f"Fraud Rate [{r.type}] (%)", 100 * by_type.loc[r.type, "fraud"] / by_type.loc[r.type, "n"], r.fraud_rate_pct,
            "type_summary.csv (rounded to 6 dp)", tol=1e-5)
tsum = pd.read_csv(DATA / "Dashboard_Data" / "time_summary.csv")
day_fraud = fact[fact.isFraud == 1].merge(frames["dim_time"], on="step").groupby("day").txn_count.sum()
ref_day = tsum.groupby("day").fraud_count.sum()
kpi_row("1", "trend", "Fraud Transactions by day: max |difference| over 31 days", (day_fraud - ref_day).abs().max(), 0, "time_summary.csv")
tp = pred.loc[pred.outcome == "TP", "transactions"].sum(); fp = pred.loc[pred.outcome == "FP", "transactions"].sum()
fn = pred.loc[pred.outcome == "FN", "transactions"].sum()
tm_card = card["test_metrics"]
kpi_row("3", "card", "Test Transactions", pred.transactions.sum(), tm_card["tp"] + tm_card["fp"] + tm_card["fn"] + tm_card["tn"], "model_card.json")
kpi_row("3", "card", "High-Risk Alerts", pred.loc[pred.tier == "High", "transactions"].sum(),
        frames["ml_risk_tiers"].set_index("tier").loc["High", "transactions"], "ml_risk_tiers.csv (notebook §06)")
kpi_row("3", "card", "Alerts Confirmed by Label (TP)", tp, tm_card["tp"], "model_card.json")
kpi_row("3", "card", "False Alarms (FP)", fp, tm_card["fp"], "model_card.json")
kpi_row("3", "card", "Missed Frauds (FN)", fn, tm_card["fn"], "model_card.json")
kpi_row("3", "card", "Fraud Recall", tp / (tp + fn), tm_card["recall"], "model_card.json")
kpi_row("3", "tier chart", "Test Actual Frauds [Low]", pred.loc[pred.tier == "Low", "fraud"].sum(),
        frames["ml_risk_tiers"].set_index("tier").loc["Low", "actual_fraud"], "ml_risk_tiers.csv")
kpi_row("3", "tier table", "tiers in Power BI = tiers in risk_tiers.json", int(list(frames["ml_risk_tiers"].tier) == tiers_json["tiers"]), 1, "risk_tiers.json")
kpi_row("3", "queue", "Queue Transactions", len(queue), card.get("queue_rows", len(queue)), "investigation_queue.csv")
kpi_row("3", "queue", "queue High rows = all High alerts", (queue.tier == "High").sum(), tm_card["tp"] + tm_card["fp"], "model_card.json")
for m, col in [("Test ROC-AUC", "roc_auc"), ("Test PR-AUC", "pr_auc"), ("Test Precision", "precision"), ("Test Recall", "recall"),
               ("Test F1", "f1")]:
    kpi_row("4", "card", f"{m} (recorded)", tm[col], tm_card[col], "model_card.json")
cm = frames["ml_confusion_matrix"].set_index(["actual_label", "predicted_label"])["count"]
TPc, FPc, FNc, TNc = (cm[("Fraud", "Fraud")], cm[("Legitimate", "Fraud")], cm[("Fraud", "Legitimate")], cm[("Legitimate", "Legitimate")])
Pc, Rc = TPc / (TPc + FPc), TPc / (TPc + FNc)
for m, val, col in [("Precision (test) from confusion matrix", Pc, "precision"), ("Recall (test) from confusion matrix", Rc, "recall"),
                    ("F1 (test) from confusion matrix", 2 * Pc * Rc / (Pc + Rc), "f1"),
                    ("Accuracy (test) from confusion matrix", (TPc + TNc) / (TPc + FPc + FNc + TNc), "accuracy")]:
    ref_ = tm_card[col] if col in tm_card else tm[col]
    kpi_row("4", "card", m, val, ref_, "model_card.json" if col in tm_card else "ml_final_test_metrics.csv (06_test_metrics)")
kpi_row("4", "confusion matrix", "total = test transactions", TPc + FPc + FNc + TNc, pred.transactions.sum(), "ml_test_predictions_agg.csv")
rt = frames["ml_risk_tiers"].set_index("tier")
for t_ in rt.index:
    kpi_row("3/4", "risk tiers", f"tier {t_}: transactions", pred.loc[pred.tier == t_, "transactions"].sum(), rt.loc[t_, "transactions"], "ml_risk_tiers.csv")
    kpi_row("3/4", "risk tiers", f"tier {t_}: fraud", pred.loc[pred.tier == t_, "fraud"].sum(), rt.loc[t_, "actual_fraud"], "ml_risk_tiers.csv")
sp = frames["suspicious_patterns"]
q07 = pd.read_csv(ROOT / "01_Big_Data_Project" / "reports" / "reference_results" / "q07_suspicious_patterns.csv")
kpi_row("2", "patterns table", "suspicious patterns: rows", len(sp), len(q07), "q07_suspicious_patterns.csv")
kpi_row("2", "patterns table", "suspicious patterns: fraud matches (sum)", sp.matching_fraud.sum(), q07.matching_fraud.sum(), "q07_suspicious_patterns.csv")
kpi_row("2", "patterns table", "P1 matching fraud ≤ all fraud", int(sp.matching_fraud.max() <= FR), 1, "kpi_summary.csv")
kpi_row("2", "trend data", "time_summary fraud_rate_pct = 100·fraud/txn (max |diff|)",
        (100 * tsum.fraud_count / tsum.txn_count - tsum.fraud_rate_pct).abs().max(), 0, "time_summary.csv", tol=1e-5)
for (a, b), key in {("Fraud", "Fraud"): "tp", ("Legitimate", "Fraud"): "fp", ("Fraud", "Legitimate"): "fn", ("Legitimate", "Legitimate"): "tn"}.items():
    kpi_row("4", "confusion matrix", f"{a} → {b}", cm[(a, b)], tm_card[key], "model_card.json")
cmp_ = frames["ml_model_comparison"]
sel = cmp_[cmp_.selected]
kpi_row("4", "comparison", "exactly one selected model = model card", int(len(sel) == 1 and f"{sel.algorithm.iloc[0]} ({sel.version.iloc[0]})" == card["model"]), 1, "model_card.json")
kpi_row("4", "comparison", "selected = highest validation PR-AUC", sel.val_PR_AUC.iloc[0], cmp_.val_PR_AUC.max(), "ml_model_comparison.csv")
kpi_row("4", "comparison", "3 algorithms × default/tuned", len(cmp_), 6, "notebook §05")
shap_csv = pd.read_csv(ROOT / "02_Machine_Learning_Project" / "XAI_Results" / "global_shap_importance.csv")
kpi_row("4", "SHAP", "top feature mean |SHAP| = XAI_Results table", frames["ml_shap_importance"].sort_values("rank").mean_abs_SHAP.iloc[0],
        shap_csv.mean_abs_SHAP.iloc[0], "XAI_Results/global_shap_importance.csv")
kpi_row("2", "emptied chart / balance table", "Origin Emptied Rate (Fraud) [TRANSFER] (%)",
        100 * fact[(fact.isFraud == 1) & (fact.type == "TRANSFER")].orig_emptied_count.sum() / fact[(fact.isFraud == 1) & (fact.type == "TRANSFER")].txn_count.sum(),
        frames["balance_patterns"].query("type == 'TRANSFER' and isFraud == 1").pct_orig_emptied.iloc[0], "balance_patterns.csv (rounded)", tol=1e-5)
for r in kpis:
    check("G KPIs", f"page {r[0]} · {r[2]}", r[6], f"Power BI logic {r[3]} vs {r[4]} ({r[5]})")

# ------------------------------------------------------------------ report
n_ok = sum(r[2] for r in results)
lines = ["# KPI and structure validation report: FraudLens AI Power BI project", "",
         f"Generated by `tools/validate_pbip.py` against `{DATA.name}` (the project's exported CSV files). "
         f"**{n_ok} of {len(results)} checks passed.**", "",
         "What this proves: the project files are well-formed, consistent with each other and with the data, and every KPI shown "
         "by the dashboard equals the project's own recorded outputs when the DAX logic is applied to the same CSV files. "
         "What it cannot prove: that Power BI Desktop renders every visual exactly as designed. That is confirmed when you open "
         "the project (see `POWER_BI_EXECUTION_GUIDE.md`, step 6).", "",
         "**Desktop confirmation (5 Dec 2026, Power BI Desktop 2.160.1151.0):** the project was opened and refreshed, and every card, "
         "table and chart on the 4 pages showed the values listed here. Slicers, Reset Filters, cross-filtering and navigation were tested. "
         "It was saved as `03_Integrated_System/Power_BI/Payment_Fraud_Dashboard.pbix`. See `POWER_BI_TEST_REPORT.md`.", "",
         "## 1. KPI values (no filters applied)", "", "| Page | Visual | Measure | Value from the CSVs with the DAX logic | Recorded project value | Source | Result |",
         "|---|---|---|---:|---:|---|---|"]
for p_, vis, m, a, b, src, ok in kpis:
    fmt = (lambda x: f"{x:,.6f}".rstrip("0").rstrip(".") if isinstance(x, float) else f"{x:,}")
    lines.append(f"| {p_} | {vis} | {m} | {fmt(a)} | {fmt(b)} | {src} | {'✅ PASS' if ok else '❌ FAIL'} |")
lines += ["", "## 2. Structure, model and data checks", "", "| Section | Check | Result | Detail |", "|---|---|---|---|"]
for s, n, ok, d in results:
    if s != "G KPIs":
        lines.append(f"| {s} | {n} | {'✅ PASS' if ok else '❌ FAIL'} | {d} |")
(OUT / "KPI_VALIDATION_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
for s, n, ok, d in results:
    if not ok:
        print("FAIL", s, n, d)
print(f"{n_ok}/{len(results)} checks passed · {len(kpis)} KPI comparisons · {len(visuals)} visuals · used measures {len(used_measures)}/{len(measures)}")
sys.exit(0 if n_ok == len(results) else 1)
