"""Builds the FraudLens AI Power BI Project (PBIP): TMDL semantic model + PBIR report + theme.

Run:  python build_pbip.py            (from this folder; writes ../Payment_Fraud_Dashboard.*)
Nothing here contains data: Power BI Desktop loads the project's CSV files through the DataFolder parameter.
"""
import json
import shutil
import uuid
from pathlib import Path

from pbip_spec import (ADDED, BLUE, GREEN, HIDDEN, MEASURES, MUTED, NAVY, ORANGE, PAGE_BG, RED, RELATIONSHIPS, REMOVED, RENAMES,
                       SORT_BY, TABLES, TEAL, TEXT)

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
NAME = "Payment_Fraud_Dashboard"
SM = OUT / f"{NAME}.SemanticModel"
RP = OUT / f"{NAME}.Report"
DEFAULT_DATA_FOLDER = r"C:\FraudLens_AI\04_Datasets_and_Artifacts"
NS = uuid.UUID("6f1c3a52-8d1e-4f3b-9a43-0f5c2a1b7e10")          # stable ids → stable diffs
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TAB = "\t"


def tag(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


def q(name):  # TMDL object name: always single-quoted (allowed for every name; avoids clashes with TMDL keywords like type)
    return "'" + name.replace("'", "''") + "'"


M_TYPE = {"int": "Int64.Type", "num": "type number", "text": "type text", "bool": "type logical"}
TMDL_TYPE = {"int": "int64", "num": "double", "text": "string", "bool": "boolean"}


def final_columns(t):
    cols = {RENAMES.get(t, {}).get(c, c): ty for c, ty in TABLES[t][1].items() if c not in REMOVED.get(t, [])}
    for name, ty, _ in ADDED.get(t, []):
        cols[name] = ty
    return cols


PCT_COLS = {"precision_in_tier", "share_of_all_fraud", "cumulative_recall"}
KEY_INTS = {"step", "day", "hour_of_day", "week", "type_order", "is_fraud_prone", "bucket_order", "isFraud", "isFlaggedFraud",
            "fraud_id", "orig_emptied", "dest_zero_both", "tier_order", "rank", "predicted_suspicious", "actual_order", "predicted_order"}


def column_format(t, c, ty):
    if ty == "int":
        return "0" if c in KEY_INTS else "#,0"
    if ty != "num":
        return None
    if c in PCT_COLS:
        return "0.00%"
    if t.startswith("ml_") or c == "risk_score":
        return "0.0000"
    if c.startswith("pct_"):
        return "0.00"
    return "#,0.00"


def m_query(t):
    path, cols = TABLES[t]
    typed = ", ".join(f'{{"{c}", {M_TYPE[ty]}}}' for c, ty in cols.items())
    steps = [f'Source = Csv.Document(File.Contents(DataFolder & "\\{path}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv])',
             'Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])',
             f'Typed = Table.TransformColumnTypes(Promoted, {{{typed}}}, "en-US")']
    last = "Typed"
    if t in REMOVED:
        steps.append(f'Removed = Table.RemoveColumns({last}, {{{", ".join(chr(34) + c + chr(34) for c in REMOVED[t])}}})'); last = "Removed"
    if t in RENAMES:
        pairs = ", ".join(f'{{"{a}", "{b}"}}' for a, b in RENAMES[t].items())
        steps.append(f"Renamed = Table.RenameColumns({last}, {{{pairs}}})"); last = "Renamed"
    for i, (name, ty, expr) in enumerate(ADDED.get(t, [])):
        steps.append(f'Added{i} = Table.AddColumn({last}, "{name}", each {expr}, {M_TYPE[ty]})'); last = f"Added{i}"
    body = ["let"] + [f"    {s}," for s in steps[:-1]] + [f"    {steps[-1]}", "in", f"    {last}"]
    return body


def table_tmdl(t):
    lines = [f"table {q(t)}", f"{TAB}lineageTag: {tag('t', t)}", ""]
    for name, dax, fmt, folder in MEASURES.get(t, []):
        lines.append(f"{TAB}measure {q(name)} = {dax}")
        if fmt:
            lines.append(f"{TAB*2}formatString: {fmt}")
        if folder:
            lines.append(f"{TAB*2}displayFolder: {folder}")
        lines += [f"{TAB*2}lineageTag: {tag('m', t, name)}", ""]
    for c, ty in final_columns(t).items():
        numeric = ty in ("int", "num")
        lines += [f"{TAB}column {q(c)}", f"{TAB*2}dataType: {TMDL_TYPE[ty]}"]
        fmt = column_format(t, c, ty)
        if fmt:
            lines.append(f"{TAB*2}formatString: {fmt}")
        if (t, c) in HIDDEN:
            lines.append(f"{TAB*2}isHidden")
        lines += [f"{TAB*2}lineageTag: {tag('c', t, c)}", f"{TAB*2}summarizeBy: {'sum' if numeric and t in ('fact_transactions_agg',) and c not in ('step', 'isFraud', 'isFlaggedFraud') else 'none'}",
                  f"{TAB*2}sourceColumn: {c}"]
        if (t, c) in SORT_BY:
            lines.append(f"{TAB*2}sortByColumn: {q(SORT_BY[(t, c)])}")
        lines += ["", f"{TAB*2}annotation SummarizationSetBy = Automatic", ""]
    lines += [f"{TAB}partition {q(t)} = m", f"{TAB*2}mode: import", f"{TAB*2}source ="]
    lines += [f"{TAB*3}{ln}" for ln in m_query(t)]
    lines += ["", f"{TAB}annotation PBI_ResultType = Table", ""]
    return "\n".join(lines)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def jwrite(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ====================================================================== semantic model
def build_model():
    d = SM / "definition"
    jwrite(SM / "definition.pbism", {"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                     "version": "4.0", "settings": {}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n\n")
    order = ["DataFolder"] + list(TABLES)
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US",
             "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
             "annotation PBI_QueryOrder = " + json.dumps(order), "",
             "annotation __PBI_TimeIntelligenceEnabled = 0", ""]
    model += [f"ref table {q(t)}" for t in TABLES] + [""]
    write(d / "model.tmdl", "\n".join(model))
    write(d / "expressions.tmdl",
          f'expression DataFolder = "{DEFAULT_DATA_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
          f"\tlineageTag: {tag('e', 'DataFolder')}\n\n\tannotation PBI_ResultType = Text\n\n")
    for t in TABLES:
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t))
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {tag('r', ft, fc, tt, tc)}", f"\tfromColumn: {q(ft)}.{q(fc)}", f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))


# ====================================================================== report helpers
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def color(hex_):
    return {"solid": {"color": lit(hex_)}}


def measure(table, name):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}, "queryRef": f"{table}.{name}",
            "nativeQueryRef": name}


def column(table, name, display=None):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}, "queryRef": f"{table}.{name}",
         "nativeQueryRef": name}
    if display:
        p["displayName"] = display
    return p


def container(title=None, subtitle=None, bg=True):
    o = {}
    if title:
        o["title"] = [{"properties": {"show": lit(True), "text": lit(title), "fontColor": color(TEXT), "fontSize": lit(11)}}]
    if subtitle:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitle), "fontColor": color(MUTED)}}]
    o["background"] = [{"properties": {"show": lit(bg), "color": color("#FFFFFF"), "transparency": lit(0)}}]
    o["border"] = [{"properties": {"show": lit(True), "color": color("#DDE3EC"), "radius": lit(6)}}]
    return o


class Page:
    def __init__(self, name, display, subtitle):
        self.name, self.display, self.visuals, self.n = name, display, [], 0
        self.header(display, subtitle)

    def add(self, vname, x, y, w, h, visual, z=None):
        self.n += 1
        self.visuals.append({"$schema": f"{SCHEMA}/item/report/definition/visualContainer/1.0.0/schema.json",
                             "name": f"{self.name}_{vname}",
                             "position": {"x": x, "y": y, "z": z if z is not None else self.n * 100, "width": w, "height": h, "tabOrder": self.n * 100},
                             "visual": visual})

    def text(self, vname, x, y, w, h, runs, bg=None, z=None):
        paragraphs = [{"textRuns": [{"value": t, "textStyle": style} for t, style in para]} for para in runs]
        v = {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
             "visualContainerObjects": {"background": [{"properties": {"show": lit(bg is not None), "color": color(bg or "#FFFFFF"), "transparency": lit(0)}}]}}
        self.add(vname, x, y, w, h, v, z)

    def header(self, title, subtitle):
        self.text("header", 0, 0, 1280, 58, [[("FraudLens AI  ", {"fontWeight": "bold", "fontSize": "15pt", "color": "#FFFFFF"}),
                                               ("|  " + title, {"fontSize": "12pt", "color": "#CFE3F7"})],
                                              [(subtitle, {"fontSize": "8pt", "color": "#9FC3E6"})]], bg=NAVY, z=0)
        self.add("nav", 610, 12, 658, 34, {"visualType": "pageNavigator", "visualContainerObjects": {
            "background": [{"properties": {"show": lit(False)}}]}}, z=5000)
        self.text("footer", 0, 684, 1280, 36, [[("PaySim is a SYNTHETIC dataset (simulated mobile-money transactions, no real customers). "
                                                  "Risk scores and alerts are model predictions for human review, not confirmed fraud. "
                                                  "'Fraud' counts use the simulator's isFraud label.", {"fontSize": "7.5pt", "color": MUTED})]], z=10)

    def card(self, vname, x, y, w, h, table, m, label, color_hex=None, font=18, show_label=True):
        objs = {"labels": [{"properties": {"fontSize": lit(font), "color": color(color_hex or NAVY), "labelDisplayUnits": lit(1)}}],
                "categoryLabels": [{"properties": {"show": lit(show_label), "fontSize": lit(9), "color": color(MUTED)}}]}
        v = {"visualType": "card", "query": {"queryState": {"Values": {"projections": [{**measure(table, m), "displayName": label}]}}},
             "objects": objs, "visualContainerObjects": container()}
        self.add(vname, x, y, w, h, v)

    def chart(self, vname, kind, x, y, w, h, category, values, title, subtitle=None, series=None, colors=None, sort=None, extra=None):
        qs = {"Y": {"projections": values}}
        if category is not None:
            qs = {"Category": {"projections": [category]}, **qs}
        if series:
            qs["Series"] = {"projections": [series]}
        v = {"visualType": kind, "query": {"queryState": qs},
             "objects": {"labels": [{"properties": {"show": lit(kind != "lineChart"), "fontSize": lit(8)}}]},
             "visualContainerObjects": container(title, subtitle)}
        if kind == "donutChart":
            v["objects"]["labels"] = [{"properties": {"show": lit(True), "labelStyle": lit("Category, percent of total"), "fontSize": lit(8)}}]
        if colors:
            v["objects"]["dataPoint"] = [{"properties": {"fill": color(c)}, "selector": {"metadata": ref}} for ref, c in colors.items()]
            if len(colors) == 1 and kind != "donutChart":       # single series: also set the default colour
                v["objects"]["dataPoint"].insert(0, {"properties": {"defaultColor": color(next(iter(colors.values())))}})
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0]["field"], "direction": sort[1]}], "isDefaultSort": True}
        if extra:
            for k, val in extra.items():
                v["objects"][k] = val
        self.add(vname, x, y, w, h, v)

    def table(self, vname, x, y, w, h, fields, title, subtitle=None, sort=None):
        v = {"visualType": "tableEx", "query": {"queryState": {"Values": {"projections": fields}}},
             "objects": {"columnHeaders": [{"properties": {"fontColor": color("#FFFFFF"), "backColor": color(NAVY)}}]},
             "visualContainerObjects": container(title, subtitle)}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0]["field"], "direction": sort[1]}], "isDefaultSort": True}
        self.add(vname, x, y, w, h, v)

    def slicer(self, vname, x, y, w, h, field, title, mode="Dropdown"):
        v = {"visualType": "slicer", "query": {"queryState": {"Values": {"projections": [field]}}},
             "objects": {"data": [{"properties": {"mode": lit(mode)}}],
                         "header": [{"properties": {"show": lit(True), "text": lit(title), "fontColor": color(NAVY)}}]},
             "visualContainerObjects": container()}
        self.add(vname, x, y, w, h, v)


# ====================================================================== pages
FT, PR, FM, CM = "fact_transactions_agg", "ml_test_predictions_agg", "ml_final_test_metrics", "ml_confusion_matrix"
FRAUD = f"{FT}.Fraud Transactions"


def reset_button(p, x, y, w=104, h=72):
    """'Clear all slicers' action button (Power BI built-in action; resets every slicer on the page)."""
    sel = {"id": "default"}
    v = {"visualType": "actionButton",
         "objects": {"icon": [{"properties": {"shapeType": lit("blank")}, "selector": sel}],
                     "text": [{"properties": {"show": lit(True), "text": lit("Reset filters"), "fontColor": color("#FFFFFF"),
                                              "fontSize": lit(10), "bold": lit(True)}, "selector": sel}],
                     "fill": [{"properties": {"show": lit(True), "fillColor": color(BLUE), "transparency": lit(0)}, "selector": sel}],
                     "outline": [{"properties": {"show": lit(False)}, "selector": sel}]},
         "visualContainerObjects": {"visualLink": [{"properties": {"show": lit(True), "type": lit("ClearAllSlicers")}}],
                                    "title": [{"properties": {"show": lit(False)}}],
                                    "background": [{"properties": {"show": lit(True), "color": color(BLUE), "transparency": lit(0)}}],
                                    "border": [{"properties": {"show": lit(True), "color": color(BLUE), "radius": lit(6)}}]}}
    p.add("reset", x, y, w, h, v)


def page1():
    p = Page("p1_executive", "Executive Overview",
             "All 6,362,620 PaySim mobile-money transactions, processed with PySpark: volume, fraud and where it happens")
    cards = [("Total Transactions", "Total transactions", NAVY), ("Legitimate Transactions", "Legitimate transactions", GREEN),
             ("Fraud Transactions", "Fraud transactions (isFraud)", RED), ("Fraud Rate", "Fraud rate (all transactions)", RED),
             ("Fraud Amount", "Total fraud amount", RED), ("Fraud Amount Share", "Fraud share of amount", ORANGE)]
    for i, (m, label, c) in enumerate(cards):
        p.card(f"card{i}", 16 + i * 209, 70, 201, 96, FT, m, label, c)
    p.chart("donut", "donutChart", 16, 178, 400, 250, None, [measure(FT, "Legitimate Transactions"), measure(FT, "Fraud Transactions")],
            "Fraud distribution: fraud vs legitimate", "fraud is 0.13 % of all transactions",
            colors={f"{FT}.Legitimate Transactions": GREEN, FRAUD: RED})
    p.chart("volume", "lineChart", 428, 178, 836, 250, column("dim_time", "day", "Simulated day"), [measure(FT, "Total Transactions")],
            "Transaction volume trend by simulated day", "step = simulated hour; day = (step − 1) ÷ 24 + 1 (no real dates)",
            colors={f"{FT}.Total Transactions": NAVY}, sort=(column("dim_time", "day"), "Ascending"))
    p.chart("fraud_type", "clusteredBarChart", 16, 436, 616, 244, column("dim_type", "type", "Transaction type"),
            [measure(FT, "Fraud Transactions")], "Fraud by transaction type", "fraud exists only in TRANSFER and CASH_OUT",
            colors={FRAUD: RED}, sort=(measure(FT, "Fraud Transactions"), "Descending"))
    p.chart("type_dist", "clusteredColumnChart", 648, 436, 616, 244, column("dim_type", "type", "Transaction type"),
            [measure(FT, "Total Transactions")], "Transaction volume by type", "number of transactions per type",
            colors={f"{FT}.Total Transactions": BLUE}, sort=(column("dim_type", "type"), "Ascending"))
    return p


def page2():
    p = Page("p2_fraud", "Fraud Analysis", "Big Data layer · how, when and where fraud happens (all transactions; label = simulator's isFraud)")
    p.slicer("sl_type", 16, 64, 190, 72, column("dim_type", "type", "Transaction type"), "Transaction type")
    p.slicer("sl_status", 214, 64, 190, 72, column("dim_fraud_status", "fraud_status", "Fraud status"), "Fraud status (label)")
    p.slicer("sl_day", 412, 64, 268, 72, column("dim_time", "day", "Simulated day"), "Simulated day", mode="Between")
    reset_button(p, 688, 64)
    for i, (m, label, c) in enumerate([("Fraud Transactions", "Fraud transactions", RED), ("Fraud Rate", "Fraud rate", RED),
                                       ("Average Fraud Amount", "Average fraud amount", ORANGE)]):
        p.card(f"card{i}", 800 + i * 156, 64, 148, 72, FT, m, label, c)
    p.chart("rate_type", "clusteredColumnChart", 16, 144, 300, 252, column("dim_type", "type", "Transaction type"),
            [measure(FT, "Fraud Rate")], "Fraud rate by transaction type", "fraud ÷ all transactions of that type",
            colors={f"{FT}.Fraud Rate": RED}, sort=(column("dim_type", "type"), "Ascending"))
    p.chart("trend", "lineChart", 324, 144, 340, 252, column("dim_time", "day", "Simulated day"), [measure(FT, "Fraud Transactions")],
            "Fraud trend over time", "fraud transactions per simulated day", colors={FRAUD: RED},
            sort=(column("dim_time", "day"), "Ascending"))
    p.chart("amount", "clusteredColumnChart", 672, 144, 300, 252, column("dim_amount_bucket", "amount_bucket", "Amount bucket"),
            [measure(FT, "Fraud Amount")], "Amount analysis: fraud amount by size", "total fraud amount per amount bucket",
            colors={f"{FT}.Fraud Amount": RED}, sort=(column("dim_amount_bucket", "amount_bucket"), "Ascending"))
    p.chart("emptied", "clusteredBarChart", 980, 144, 284, 252, column("dim_type", "type", "Transaction type"),
            [measure(FT, "Origin Emptied Rate (Fraud)"), measure(FT, "Origin Emptied Rate (Legitimate)")],
            "Origin account emptied", "share left at a 0 balance: fraud vs legitimate",
            colors={f"{FT}.Origin Emptied Rate (Fraud)": RED, f"{FT}.Origin Emptied Rate (Legitimate)": GREEN})
    p.table("patterns", 16, 404, 620, 276, [column("suspicious_patterns", "pattern", "Suspicious pattern"),
                                            column("suspicious_patterns", "matching_fraud", "Fraud matched"),
                                            column("suspicious_patterns", "fraud_rate_pct", "Rate %"),
                                            column("suspicious_patterns", "fraud_coverage_pct", "Of all fraud %")],
            "Suspicious transaction patterns (all 6.36M transactions, not filtered by slicers)",
            "rule-style patterns from Spark SQL; a match is not proof of fraud")
    p.table("balance", 644, 404, 620, 276, [column("balance_patterns", "type", "Type"), column("dim_fraud_status", "fraud_status", "Status"),
                                            column("balance_patterns", "txn_count", "Transactions"), column("balance_patterns", "avg_amount", "Avg amount"),
                                            column("balance_patterns", "pct_orig_emptied", "% origin emptied"),
                                            column("balance_patterns", "pct_dest_zero_both", "% dest. 0 → 0"),
                                            column("balance_patterns", "pct_orig_error", "% origin balance error")],
            "Balance-related patterns by type and fraud status", "the simulator's balance signature: the main reason the model scores so high")
    return p


def page3():
    p = Page("p3_investigation", "Transaction Investigation",
             "ML layer · unseen test split (553,414 TRANSFER / CASH_OUT) scored by the saved model + the investigation queue")
    p.slicer("sl_tier", 16, 64, 180, 72, column("ml_risk_tiers", "tier", "Risk tier"), "Risk tier (ML)")
    p.slicer("sl_type", 204, 64, 180, 72, column("dim_type", "type", "Transaction type"), "Transaction type")
    reset_button(p, 392, 64)
    cards = [("Alerts in Selection", "High-risk alerts", NAVY), ("Alerts Confirmed by Label (TP)", "Alerts that are fraud (TP)", RED),
             ("False Alarms (FP)", "False alarms (FP)", ORANGE), ("Missed Frauds (FN)", "Missed frauds (FN)", ORANGE),
             ("Fraud Recall", "Fraud recall (test)", GREEN)]
    for i, (m, label, c) in enumerate(cards):
        p.card(f"card{i}", 504 + i * 153, 64, 145, 72, PR, m, label, c)
    p.table("tiers", 16, 144, 520, 114, [column("ml_risk_tiers", "tier", "Tier"), column("ml_risk_tiers", "score_range", "Risk score"),
                                         column("ml_risk_tiers", "transactions", "Transactions"), column("ml_risk_tiers", "actual_fraud", "Fraud (label)"),
                                         column("ml_risk_tiers", "false_alarms", "False alarms"), column("ml_risk_tiers", "cumulative_recall", "Cum. recall")],
            "Risk tiers (thresholds from validation; test split)", "Medium tier not used: no validated band ≥ 5× fraud lift")
    p.chart("tier_fraud", "clusteredBarChart", 16, 266, 520, 124, column("ml_risk_tiers", "tier", "Tier"),
            [measure(PR, "Test Actual Frauds")], "Fraud cases by risk tier (test split)", None, colors={f"{PR}.Test Actual Frauds": RED},
            sort=(column("ml_risk_tiers", "tier"), "Ascending"))
    p.chart("risk_dist", "clusteredColumnChart", 16, 398, 520, 140, column("investigation_queue", "risk_band", "Risk score band"),
            [measure("investigation_queue", "Queue Transactions")], "Transaction risk distribution (queue)",
            "queue = all alerts + 500 highest non-alerted + 3,000 random Low", colors={"investigation_queue.Queue Transactions": BLUE},
            sort=(column("investigation_queue", "risk_band"), "Ascending"))
    p.text("explain", 16, 546, 520, 134, [
        [("What these fields can and cannot establish", {"fontWeight": "bold", "fontSize": "10pt", "color": NAVY})],
        [("Can: rank transactions by model risk score, show the SHAP reason behind each score, and compare alerts with the "
          "simulator's isFraud label on unseen test data.", {"fontSize": "8.5pt", "color": TEXT})],
        [("Cannot: prove fraud, identify customers (account IDs are removed) or give real dates. A risk score is a ranking, "
          "not a calibrated probability. PaySim is synthetic, so real-world accuracy would be lower.", {"fontSize": "8.5pt", "color": TEXT})]],
        bg="#FFFFFF")
    p.table("queue", 548, 144, 716, 536, [column("investigation_queue", "transaction_ref", "Transaction"),
                                          column("investigation_queue", "type", "Type"),
                                          column("investigation_queue", "amount", "Amount"),
                                          column("investigation_queue", "risk_score", "Risk score"),
                                          column("investigation_queue", "tier", "Tier"),
                                          column("investigation_queue", "review_flag", "Model output"),
                                          column("investigation_queue", "reason_1", "Main SHAP reason"),
                                          column("investigation_queue", "synthetic_label", "Simulator label")],
            "Suspicious transactions: investigation queue, highest risk first",
            "a flag means 'review this', not proven fraud · open the Streamlit app to review a case",
            sort=(column("investigation_queue", "risk_score"), "Descending"))
    return p


def page4():
    p = Page("p4_ml", "Machine Learning Performance",
             "ML layer · 3 algorithms compared on validation; the selected model evaluated once on the untouched test split")
    cards = [(CM, "Precision (test)", "Precision (test)", NAVY), (CM, "Recall (test)", "Recall (test)", NAVY),
             (CM, "F1 (test)", "F1-score (test)", NAVY), (FM, "Test ROC-AUC (recorded)", "ROC-AUC (test)", NAVY),
             (FM, "Test PR-AUC (recorded)", "PR-AUC (test)", NAVY), (CM, "Accuracy (test)", "Accuracy (test)", MUTED),
             (CM, "CM False Positives", "False positives", RED), (CM, "CM False Negatives", "False negatives", RED)]
    for i, (home, m, label, c) in enumerate(cards):
        p.card(f"card{i}", 16 + i * 157, 64, 149, 76, home, m, label, c)
    p.chart("cmp", "clusteredColumnChart", 16, 148, 330, 254, column("ml_model_comparison", "algorithm", "Algorithm"),
            [measure("ml_model_comparison", "Validation PR-AUC")], "Model comparison: validation PR-AUC",
            "default vs tuned · axis starts at 0.99", series=column("ml_model_comparison", "version", "Version"),
            extra={"valueAxis": [{"properties": {"start": lit(0.99), "end": lit(1.0)}}]})
    p.table("cmp_table", 354, 148, 560, 254, [column("ml_model_comparison", "algorithm", "Algorithm"), column("ml_model_comparison", "version", "Version"),
                                              column("ml_model_comparison", "selected", "Selected"),
                                              column("ml_model_comparison", "val_precision", "Precision"), column("ml_model_comparison", "val_recall", "Recall"),
                                              column("ml_model_comparison", "val_F1", "F1"), column("ml_model_comparison", "val_PR_AUC", "PR-AUC"),
                                              column("ml_model_comparison", "FP", "FP"), column("ml_model_comparison", "FN", "FN")],
            "Precision, recall, F1 and PR-AUC per algorithm (validation)", "selection = highest validation PR-AUC; test used once")
    p.table("cv", 922, 148, 342, 254, [column("ml_cross_validation", "algorithm", "Algorithm"), column("ml_cross_validation", "version", "Version"),
                                       column("ml_cross_validation", "cv_PR_AUC_mean", "CV PR-AUC"),
                                       column("ml_cross_validation", "cv_PR_AUC_std", "± std")],
            "3-fold cross-validation", "development sample")
    v = {"visualType": "pivotTable", "query": {"queryState": {
        "Rows": {"projections": [column(CM, "actual_label", "Actual (label)")]},
        "Columns": {"projections": [column(CM, "predicted_label", "Predicted")]},
        "Values": {"projections": [measure(CM, "Confusion Count")]}}},
        "objects": {"columnHeaders": [{"properties": {"fontColor": color("#FFFFFF"), "backColor": color(NAVY)}}]},
        "visualContainerObjects": container("Confusion matrix (test)", "rows = simulator label · columns = model")}
    p.add("confusion", 16, 410, 300, 132, v)
    p.table("tiers", 16, 550, 300, 130, [column("ml_risk_tiers", "tier", "Tier"), column("ml_risk_tiers", "transactions", "Transactions"),
                                          column("ml_risk_tiers", "actual_fraud", "Fraud"),
                                          column("ml_risk_tiers", "cumulative_recall", "Cum. recall")],
            "Risk tiers (test)", None)
    p.chart("pred_type", "clusteredColumnChart", 324, 410, 330, 234, column("dim_type", "type", "Transaction type"),
            [measure(PR, "Test Actual Frauds"), measure(PR, "High-Risk Alerts")], "Prediction analysis by type (test)",
            "actual fraud (label) vs model alerts", colors={f"{PR}.Test Actual Frauds": RED, f"{PR}.High-Risk Alerts": NAVY})
    p.card("check", 324, 652, 330, 28, CM, "Metrics Check", "Metrics check", GREEN, font=9, show_label=False)
    p.chart("shap", "clusteredBarChart", 662, 410, 602, 270, column("ml_shap_importance", "feature", "Feature"),
            [measure("ml_shap_importance", "Mean |SHAP| (top 10)")], "SHAP feature importance (global, top 10): mean |SHAP| in log-odds",
            None, colors={"ml_shap_importance.Mean |SHAP| (top 10)": TEAL},
            sort=(measure("ml_shap_importance", "Mean |SHAP| (top 10)"), "Descending"),
            extra={"categoryAxis": [{"properties": {"fontSize": lit(8), "innerPadding": lit(15)}}]})
    return p


THEME = {
    "name": "FraudLens AI",
    "dataColors": [BLUE, TEAL, NAVY, ORANGE, RED, GREEN, "#7B8FA6", "#6A4CE2"],
    "background": "#FFFFFF", "foreground": TEXT, "tableAccent": NAVY,
    "good": GREEN, "neutral": ORANGE, "bad": RED, "maximum": RED, "center": ORANGE, "minimum": GREEN,
    "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": TEXT},
                    "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": MUTED},
                    "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 22, "color": NAVY},
                    "header": {"fontFace": "Segoe UI Semibold", "fontSize": 10, "color": TEXT}},
    "visualStyles": {
        "*": {"*": {"border": [{"show": True, "color": {"solid": {"color": "#DDE3EC"}}, "radius": 6}],
                    "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "dropShadow": [{"show": False}]}},
        "page": {"*": {"background": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": PAGE_BG}}}]}},
    },
}


def build_report():
    d = RP / "definition"
    jwrite(OUT / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    jwrite(RP / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/1.0.0/schema.json", "version": "4.0",
                                    "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    jwrite(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    jwrite(RP / "StaticResources" / "RegisteredResources" / "FraudLens_AI_Theme.json", THEME)
    jwrite(d / "report.json", {"$schema": f"{SCHEMA}/item/report/definition/report/1.0.0/schema.json",
                               "themeCollection": {"customTheme": {"name": "FraudLens_AI_Theme.json", "reportVersionAtImport": "5.59",
                                                                   "type": "RegisteredResources"}},
                               "layoutOptimization": "None",
                               "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                                                     "items": [{"name": "FraudLens_AI_Theme.json", "path": "FraudLens_AI_Theme.json",
                                                                "type": "CustomTheme"}]}]})
    pages = [page1(), page2(), page3(), page4()]
    jwrite(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                        "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    for p in pages:
        jwrite(d / "pages" / p.name / "page.json", {
            "$schema": f"{SCHEMA}/item/report/definition/page/1.0.0/schema.json", "name": p.name, "displayName": p.display,
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {"background": [{"properties": {"color": color(PAGE_BG), "transparency": lit(0)}}]}})
        for v in p.visuals:
            jwrite(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)
    return pages


if __name__ == "__main__":
    for path in [SM, RP]:
        if path.exists():
            shutil.rmtree(path)
    build_model()
    pages = build_report()
    jwrite(OUT / "FraudLens_AI_Theme.json", THEME)
    print(f"wrote {NAME}.pbip, {len(TABLES)} tables, {sum(len(v) for v in MEASURES.values())} measures, {len(RELATIONSHIPS)} relationships, "
          f"{len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals")


# ====================================================================== human-readable copies (generated from the same spec)
def write_docs(pages):
    from pbip_spec import RELATIONSHIPS as RELS
    names = {"int": "Whole Number", "num": "Decimal Number", "text": "Text", "bool": "True/False"}
    m = ["// FraudLens AI · Power Query (M) for every table of Payment_Fraud_Dashboard.pbip (generated by tools/build_pbip.py).",
         "// These are the SAME queries stored in the PBIP. You only need them to rebuild a table by hand:",
         "// Home › Transform data › New Source › Blank Query › Advanced Editor › paste one block › rename the query to the given name.",
         "", "// ===== Parameter: DataFolder (Text) = full path of the 04_Datasets_and_Artifacts folder, NO trailing backslash",
         f'"{DEFAULT_DATA_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]', ""]
    for t in TABLES:
        m += [f"// ===== Query name: {t}"] + m_query(t) + [""]
    write(OUT / "PowerQuery_M_Scripts.m", "\n".join(m))
    dax = ["// FraudLens AI · all DAX measures of Payment_Fraud_Dashboard.pbip (generated by tools/build_pbip.py).",
           "// Home table / display folder / format string are given above each measure. Names and columns are exactly those of the model.", ""]
    for home, ms in MEASURES.items():
        dax.append(f"// ================= home table: {home}")
        for name, expr, fmt, folder in ms:
            dax += [f"// folder: {folder or '-'} · format: {fmt or 'text'}", f"[{name}] =", f"    {expr}", ""]
    write(OUT / "DAX_Measures.dax", "\n".join(dax))
    used = defaultdict(list)
    for p in pages:
        for v in p.visuals:
            for kind, ent, prop in _fields(v["visual"]):
                used[(ent, prop)].append(p.display)
    dm = ["# FraudLens AI · Power BI data model", "",
          "Generated from `tools/pbip_spec.py`, the same definition the PBIP is built from. All tables are imported from the CSV files the "
          "project already exports. Nothing is typed in by hand, and the 6.36M-row raw CSV is **not** loaded: Spark pre-aggregates it into "
          "`fact_transactions_agg` (11,720 rows of additive counts and sums), so every KPI is exact.", "",
          f"**Parameter** `DataFolder` (Text) = the project's `04_Datasets_and_Artifacts` folder, default `{DEFAULT_DATA_FOLDER}`.", "",
          "## Tables, files and column types", "", "| Table | File (under DataFolder) | Rows | Role |", "|---|---|---:|---|"]
    roles = {"fact_transactions_agg": "Fact: all transactions, pre-aggregated (step × type × fraud × flag × amount bucket × dest. type)",
             "dim_time": "Dimension: simulation step (hour) → day, hour, week", "dim_type": "Dimension: transaction type",
             "dim_amount_bucket": "Dimension: amount bucket (sorted)", "dim_fraud_status": "Dimension: 0 = Legitimate, 1 = Fraud (simulator label)",
             "fraud_transactions": "Detail: the 8,213 fraud transactions (no account IDs)", "balance_patterns": "Balance behaviour by type × fraud status",
             "kpi_summary": "Reference KPI row used by the [KPI Check] measure", "ml_model_comparison": "3 algorithms × default/tuned (validation)",
             "ml_cross_validation": "3-fold CV results", "ml_final_test_metrics": "Final model on test (recorded)",
             "ml_confusion_matrix": "Test confusion matrix (recorded)", "ml_risk_tiers": "Risk tiers in use (dimension for tier)",
             "ml_shap_importance": "Global SHAP importance", "ml_test_predictions_agg": "Fact: test predictions by step × type × tier × outcome",
             "investigation_queue": "Transaction-level queue (account IDs removed in Power Query)",
             "suspicious_patterns": "Spark SQL pattern table (7 rule-style patterns over all transactions)"}
    for t, (rel, cols) in TABLES.items():
        n = sum(1 for _ in open(ROOT_DATA / rel.replace("\\", "/"), encoding="utf-8")) - 1
        dm.append(f"| `{t}` | `{rel}` | {n:,} | {roles[t]} |")
    dm += ["", "### Columns and Power BI data types", ""]
    for t in TABLES:
        cols = final_columns(t)
        dm.append(f"**{t}**: " + ", ".join(f"`{c}` ({names[ty]}{', hidden' if (t, c) in HIDDEN else ''}"
                                             f"{', sort by ' + SORT_BY[(t, c)] if (t, c) in SORT_BY else ''})" for c, ty in cols.items()))
        notes = []
        if t in REMOVED:
            notes.append("removed in Power Query: " + ", ".join(REMOVED[t]))
        if t in RENAMES:
            notes.append("renamed: " + ", ".join(f"{a} → {b}" for a, b in RENAMES[t].items()))
        if t in ADDED:
            notes.append("added in Power Query: " + ", ".join(a[0] for a in ADDED[t]))
        if notes:
            dm.append("  *(" + "; ".join(notes) + ")*")
        dm.append("")
    dm += ["There is **no Date column**: PaySim has no calendar dates. `step` is a simulated hour (1–743) and `day` = (step − 1) ÷ 24 + 1, so "
           "trends use `dim_time[day]` as a whole number.", "",
           "## Relationships (all many-to-one, single direction, active)", "", "| From (many) | To (one) |", "|---|---|"]
    dm += [f"| `{ft}[{fc}]` | `{tt}[{tc}]` |" for ft, fc, tt, tc in RELS]
    dm += ["", "Standalone tables (no relationship needed): `kpi_summary`, `ml_model_comparison`, `ml_cross_validation`, `ml_final_test_metrics`, "
           "`ml_confusion_matrix`, `ml_shap_importance`, `suspicious_patterns`. They hold recorded results and are shown as they are.", "",
           "**Why no double counting:** facts are filtered only by dimensions. The two facts (`fact_transactions_agg` for all data, "
           "`ml_test_predictions_agg` for the ML test split) are never added together, and measures always SUM the additive count columns "
           "(never COUNTROWS on aggregated rows). The risk-tier slicer filters only the ML tables; type and day slicers filter both.", "",
           "## Measures", "", f"{sum(len(v) for v in MEASURES.values())} measures; full DAX in `DAX_Measures.dax`.", "",
           "| Measure | Home table | Folder | Format | DAX |", "|---|---|---|---|---|"]
    for home, ms in MEASURES.items():
        for name, expr, fmt, folder in ms:
            dm.append(f"| {name} | {home} | {folder or ''} | {fmt or 'text'} | `{expr.replace('|', '¦')}` |")
    dm += ["", "## Pages and visuals", ""]
    for p in pages:
        dm.append(f"**{p.display}**: " + ", ".join(sorted({v['visual']['visualType'] for v in p.visuals})) + f" ({len(p.visuals)} visuals)")
    write(OUT / "DATA_MODEL.md", "\n".join(dm) + "\n")
    kinds = {"card": "Card", "donutChart": "Donut", "lineChart": "Line", "clusteredBarChart": "Bar", "clusteredColumnChart": "Column",
             "tableEx": "Table", "pivotTable": "Matrix", "slicer": "Slicer", "actionButton": "Button (Clear all slicers)",
             "textbox": "Text box", "pageNavigator": "Page navigator"}
    dd = ["# Payment_Fraud_Dashboard · dashboard design (as built)", "",
          "Generated by `tools/build_pbip.py` from the same code that builds the report, so it always matches the PBIX. Canvas 1280 × 720, "
          f"page background `{PAGE_BG}`, white cards with a light border. Colours: navy `{NAVY}` (header, neutral KPIs), blue `{BLUE}`, "
          f"teal `{TEAL}`; **red `{RED}` = fraud**, **orange `{ORANGE}` = medium / warning**, **green `{GREEN}` = normal / legitimate**.", "",
          "Every page has the same dark header (title, one-line description, page navigator) and the same footer (synthetic-data and "
          "'model prediction, not confirmed fraud' disclaimer). Pages 2 and 3 have a **Reset filters** button (Power BI's built-in "
          "*Clear all slicers* action; Ctrl + click in Desktop).", ""]
    for i, p in enumerate(pages, 1):
        dd += [f"## Page {i}: {p.display}", "", "| Visual | Type | Fields | Position (x, y, w, h) |", "|---|---|---|---|"]
        for v in p.visuals:
            vis = v["visual"]; short = v["name"].split("_", 2)[-1]
            if short in ("header", "footer", "nav"):
                continue
            title = ""
            for o in vis.get("visualContainerObjects", {}).get("title", []):
                t = o["properties"].get("text")
                if t:
                    title = t["expr"]["Literal"]["Value"].strip("'").replace("''", "'")
            if not title and vis["visualType"] in ("card", "slicer"):
                pr = [x for r in vis.get("query", {}).get("queryState", {}).values() for x in r["projections"]]
                title = pr[0].get("displayName", short) if pr else short
            if not title and vis["visualType"] == "actionButton":
                title = "Reset filters"
            flds = []
            for kind, ent, prop in _fields(vis):
                flds.append(f"[{prop}]" if kind == "Measure" else f"{ent}[{prop}]")
            pos = v["position"]
            dd.append(f"| {title or short} | {kinds.get(vis['visualType'], vis['visualType'])} | {', '.join(dict.fromkeys(flds)) or '-'} | "
                      f"{pos['x']}, {pos['y']}, {pos['width']}, {pos['height']} |")
        dd.append("")
    dd += ["## Interactivity", "", "* Slicers: page 2 (transaction type, fraud status, simulated day), page 3 (risk tier, transaction type).",
           "* Cross-filtering: default *filter/highlight* between visuals on every page.",
           "* Navigation: page navigator in every header (Ctrl + click in Desktop).",
           "* Not built (not supported by the data or not needed): calendar date hierarchy (PaySim has no dates), customer drill-through "
           "(account IDs removed), probability gauges (scores are not calibrated).", ""]
    write(OUT / "DASHBOARD_DESIGN.md", "\n".join(dd))


def _fields(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("Measure", "Column") and isinstance(v, dict) and "Property" in v:
                yield k, v["Expression"]["SourceRef"]["Entity"], v["Property"]
            yield from _fields(v)
    elif isinstance(o, list):
        for x in o:
            yield from _fields(x)


from collections import defaultdict  # noqa: E402
ROOT_DATA = OUT.parents[2] / "04_Datasets_and_Artifacts"
if __name__ == "__main__":
    write_docs(pages)
    print("wrote PowerQuery_M_Scripts.m, DAX_Measures.dax, DATA_MODEL.md, DASHBOARD_DESIGN.md")
