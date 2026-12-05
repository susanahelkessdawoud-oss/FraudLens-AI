"""Builds dashboard/fraud_dashboard.html: a self-contained interactive dashboard
generated from the Spark-exported tables in data/powerbi/ (same data as Power BI).

Run:  python dashboard/build_dashboard.py
Open dashboard/fraud_dashboard.html in any browser (works offline, no server).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd  # noqa: E402

import config as C  # noqa: E402

D = C.POWERBI_DIR


def build():
    f = pd.read_csv(D / "fact_transactions_agg.csv")
    types = C.TRANSACTION_TYPES
    buckets = [b[0] for b in C.AMOUNT_BUCKETS]
    g = (f.groupby(["step", "type", "isFraud", "isFlaggedFraud", "amount_bucket"])
          .agg(n=("txn_count", "sum"), amt=("total_amount", "sum"), ob=("sum_oldbalanceOrg", "sum"),
               nb=("sum_newbalanceOrig", "sum"), od=("sum_oldbalanceDest", "sum"),
               nd=("sum_newbalanceDest", "sum"), em=("orig_emptied_count", "sum"),
               er=("orig_error_count", "sum"), dz=("dest_zero_both_count", "sum")).reset_index())
    rows = [[int(r.step), types.index(r.type), int(r.isFraud), int(r.isFlaggedFraud), buckets.index(r.amount_bucket),
             int(r.n), round(r.amt, 2), round(r.ob, 2), round(r.nb, 2), round(r.od, 2), round(r.nd, 2),
             int(r.em), int(r.er), int(r.dz)] for r in g.itertuples()]
    card = json.load(open(next(p for p in [C.MODELS_DIR / "spark" / "model_card.json",
                                           C.MODELS_DIR / "reference" / "model_card.json"] if p.exists())))
    rec = lambda name: json.loads(pd.read_csv(D / name).to_json(orient="records"))  # noqa: E731
    data = {"types": types, "buckets": buckets, "fact": rows,
            "patterns": rec("suspicious_patterns.csv"), "metrics": rec("model_metrics.csv"),
            "cm": rec("confusion_matrix.csv"), "fi": rec("feature_importance.csv"),
            "curves": rec("model_curves.csv"), "pbt": rec("predictions_by_type.csv"),
            "kpi": rec("kpi_summary.csv")[0], "best": card["best_model"],
            "best_nb": card["best_model_no_balance_features"], "models": C.MODEL_NAMES}
    src = ("the PySpark pipeline" if (C.SQL_RESULTS_DIR / "q01_overall_kpis.csv").exists()
           else "the pandas/scikit-learn reference run of the pipeline (rebuild after running the PySpark pipeline)")
    html = TEMPLATE.replace("__SOURCE__", src).replace("/*__DATA__*/", "const DATA = " + json.dumps(data, separators=(",", ":")) + ";")
    out = ROOT / "dashboard" / "fraud_dashboard.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB, {len(rows):,} fact rows)")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FraudLens AI - Big Data Dashboard (HTML twin)</title>
<style>
:root{--bg:#f4f6f9;--card:#fff;--t1:#191919;--t2:#666;--line:#e3e6eb;--grid:#eceef2;
 --legit:#257de0;--fraud:#f47230;--m1:#257de0;--m2:#f47230;--m3:#00b894;--m4:#f2a600;--acc:#1757ac}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;background:var(--bg);color:var(--t1)}
header{background:#0f2747;color:#fff;padding:18px 28px 14px}
header h1{margin:0;font-size:21px;font-weight:600;letter-spacing:.2px}
header p{margin:6px 0 0;font-size:13px;color:#c5d3e6;max-width:1100px;line-height:1.45}
nav{display:flex;gap:4px;padding:0 28px;background:#0f2747}
nav button{background:none;border:0;color:#c5d3e6;padding:10px 16px;font:inherit;font-size:13.5px;cursor:pointer;border-bottom:3px solid transparent}
nav button.on{color:#fff;border-bottom-color:#f47230;font-weight:600}
nav button:hover{color:#fff}
.filters{display:flex;flex-wrap:wrap;gap:18px;align-items:center;padding:12px 28px;background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.filters label{font-size:12px;color:var(--t2);display:flex;align-items:center;gap:6px}
.filters select{font:inherit;font-size:13px;padding:4px 6px;border:1px solid #ccd;border-radius:6px;background:#fff}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{border:1px solid #ccd;background:#fff;border-radius:14px;padding:3px 10px;font-size:12px;cursor:pointer;color:var(--t1)}
.chip.on{background:#e8f1fc;border-color:var(--legit);color:var(--acc);font-weight:600}
.reset{margin-left:auto;font-size:12px;border:1px solid #ccd;background:#fff;border-radius:6px;padding:4px 10px;cursor:pointer}
.note{font-size:12px;color:var(--t2)}
main{padding:18px 28px 40px}
.page{display:none}.page.on{display:block}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin-bottom:14px}
.kpi{background:var(--card);border-radius:10px;padding:12px 14px;border:1px solid var(--line)}
.kpi .l{font-size:12px;color:var(--t2)}
.kpi .v{font-size:24px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}
.kpi .s{font-size:11.5px;color:var(--t2);margin-top:2px}
.kpi.fraud{border-top:3px solid var(--fraud)}.kpi.legit{border-top:3px solid var(--legit)}.kpi.neu{border-top:3px solid #9aa3af}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:12px}
.card{background:var(--card);border-radius:10px;border:1px solid var(--line);padding:12px 14px 8px;min-width:0}
.card h3{margin:0;font-size:14px;font-weight:600}
.card .sub{font-size:11.5px;color:var(--t2);margin:2px 0 6px}
.c4{grid-column:span 4}.c5{grid-column:span 5}.c6{grid-column:span 6}.c7{grid-column:span 7}.c8{grid-column:span 8}.c12{grid-column:span 12}
@media(max-width:1000px){.c4,.c5,.c6,.c7,.c8{grid-column:span 12}}
svg{display:block;width:100%;height:auto;overflow:visible}
svg text{font-family:inherit}
.ax{fill:#666;font-size:11px}.lab{fill:#191919;font-size:11px}
.hit{cursor:pointer}
.legend{display:flex;gap:14px;font-size:12px;color:var(--t2);margin:2px 0 4px;flex-wrap:wrap}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}
table{border-collapse:collapse;width:100%;font-size:12.5px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--t2);font-weight:600;border-bottom:1px solid var(--line);padding:6px 6px}
td{padding:6px 6px;border-bottom:1px solid #f1f2f4}
td.num,th.num{text-align:right}
tr.sel td{background:#e8f1fc}
tr.click{cursor:pointer}tr.click:hover td{background:#f5f8fc}
.badge{display:inline-block;font-size:10.5px;padding:1px 6px;border-radius:8px;background:#fde0d2;color:#9a3a0d;margin-left:6px}
.callout{background:#fff7f2;border:1px solid #f9c9ad;border-radius:10px;padding:10px 14px;font-size:12.5px;line-height:1.5;margin-bottom:12px}
#tip{position:fixed;pointer-events:none;background:#191919;color:#fff;font-size:12px;padding:6px 9px;border-radius:6px;opacity:0;transition:opacity .08s;z-index:20;max-width:280px;line-height:1.4}
.toggle{display:inline-flex;border:1px solid #ccd;border-radius:8px;overflow:hidden}
.toggle button{border:0;background:#fff;padding:5px 12px;font:inherit;font-size:12.5px;cursor:pointer}
.toggle button.on{background:var(--acc);color:#fff}
footer{font-size:11.5px;color:var(--t2);padding:0 28px 24px}
</style>
</head>
<body>
<header>
 <h1>FraudLens AI · Big Data Fraud Analytics</h1>
 <p>6,362,620 PaySim mobile-money transactions processed with Apache Spark (PySpark, Spark SQL, MLlib).
 This dashboard presents transaction volume, fraud patterns and machine-learning results.
 Filters apply to pages 1–3. Click a bar to cross-filter by transaction type. Hover over any mark for details.</p>
</header>
<nav id="nav"></nav>
<div class="filters" id="filters">
 <label>Days <select id="dFrom"></select> to <select id="dTo"></select></label>
 <label>Hours (step) <select id="hFrom"></select> to <select id="hTo"></select></label>
 <label>Type <span class="chips" id="typeChips"></span></label>
 <label>Fraud status <select id="status"><option value="all">All</option><option value="1">Fraud</option><option value="0">Legitimate</option></select></label>
 <button class="reset" id="reset">Reset filters</button>
</div>
<main>
 <section class="page" id="p0">
  <div class="kpis" id="k0"></div>
  <div class="grid">
   <div class="card c4"><h3>Fraud vs legitimate</h3><div class="sub">Share of transactions and of transaction value</div><div id="e1"></div></div>
   <div class="card c4"><h3>Transactions by type</h3><div class="sub">Click a bar to filter</div><div id="e2"></div></div>
   <div class="card c4"><h3>Fraud transactions by type</h3><div class="sub">Click a bar to filter</div><div id="e3"></div></div>
   <div class="card c6"><h3>Transaction trend</h3><div class="sub">Transactions per day</div><div id="e4"></div></div>
   <div class="card c6"><h3>Fraud trend</h3><div class="sub">Fraud transactions per day</div><div id="e5"></div></div>
  </div>
 </section>
 <section class="page" id="p1">
  <div class="kpis" id="k1"></div>
  <div class="grid">
   <div class="card c6"><h3>Fraud count by type</h3><div class="sub">With share of all fraud in the selection</div><div id="f1"></div></div>
   <div class="card c6"><h3>Fraud amount by type</h3><div class="sub">Total value of fraudulent transactions</div><div id="f2"></div></div>
   <div class="card c6"><h3>Fraud rate by amount</h3><div class="sub">Fraud transactions / all transactions in the bucket</div><div id="f3"></div></div>
   <div class="card c6"><h3>Fraud rate by hour of day</h3><div class="sub">Night hours have little legitimate traffic, so the rate spikes</div><div id="f4"></div></div>
   <div class="card c12"><h3>Fraud over time</h3><div class="sub">Fraud transactions per hour (step)</div><div id="f5"></div></div>
   <div class="card c12"><h3>Suspicious transaction patterns</h3><div class="sub">Rules evaluated with Spark SQL over all 6,362,620 transactions (not affected by filters)</div><div id="f6"></div></div>
  </div>
 </section>
 <section class="page" id="p2">
  <div class="kpis" id="k2"></div>
  <div class="grid">
   <div class="card c8"><h3>Transaction volume</h3><div class="sub">Transactions per hour (step)</div><div id="t1"></div></div>
   <div class="card c4"><h3>Average amount by type</h3><div class="sub">Total amount / transactions</div><div id="t2"></div></div>
   <div class="card c6"><h3>Transaction amount distribution</h3><div class="sub">Transactions per amount bucket</div><div id="t3"></div></div>
   <div class="card c6"><h3>Origin and destination balances</h3><div class="sub">Average balance before and after the transaction, by fraud status</div><div id="t4"></div></div>
   <div class="card c12"><h3>Transaction type comparison</h3><div class="sub">Every figure respects the filters</div><div id="t5"></div></div>
  </div>
 </section>
 <section class="page" id="p3">
  <div class="callout" id="mlnote"></div>
  <div style="display:flex;gap:16px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
   <span class="note">Feature set</span>
   <span class="toggle" id="fsToggle"><button data-v="full">All features</button><button data-v="no_balance">Without balance features</button></span>
   <span class="note">Threshold</span>
   <span class="toggle" id="thToggle"><button data-v="tuned_on_validation">Tuned on validation</button><button data-v="default_0.5">Default 0.5</button></span>
  </div>
  <div class="kpis" id="k3"></div>
  <div class="grid">
   <div class="card c7"><h3>Model comparison (test split)</h3><div class="sub">Click a row to select a model. Predictions are on the held-out test split: 553,414 TRANSFER/CASH_OUT rows, 1,629 actual frauds.</div><div id="m1"></div></div>
   <div class="card c5"><h3>Confusion matrix</h3><div class="sub" id="m2s"></div><div id="m2"></div></div>
   <div class="card c6"><h3>Precision, recall, F1 by model</h3><div class="sub">Test split</div><div id="m3"></div></div>
   <div class="card c6"><h3>Precision–recall curves</h3><div class="sub">Each point is a threshold from 0.01 to 0.99. The selected model is emphasised.</div><div id="m4"></div></div>
   <div class="card c6"><h3>Feature importance</h3><div class="sub" id="m5s"></div><div id="m5"></div></div>
   <div class="card c6"><h3>Predicted vs actual fraud by type</h3><div class="sub" id="m6s"></div><div id="m6"></div></div>
  </div>
 </section>
</main>
<footer>Data: PaySim synthetic dataset (Lopez-Rojas, Elmir &amp; Axelsson, 2016; Kaggle "ealaxi/paysim1"). Tables in data/powerbi/ generated by __SOURCE__; the Power BI report uses the same files.</footer>
<div id="tip"></div>
<script>
/*__DATA__*/
const PAGES=["Executive Overview","Fraud Analysis","Transaction Analysis","Machine Learning Performance"];
const TYPES=DATA.types, BUCKETS=DATA.buckets;
const MC={"Logistic Regression":"#257de0","Decision Tree":"#f47230","Random Forest":"#00b894","Gradient Boosting":"#f2a600"};
const LEGIT="#257de0", FRAUD="#f47230";
const S={page:0,dFrom:1,dTo:31,hFrom:0,hTo:23,types:new Set(TYPES),status:"all",fs:"full",th:"tuned_on_validation",model:DATA.best};
const $=id=>document.getElementById(id);
const fmtN=v=>Math.round(v).toLocaleString("en-US");
const fmtB=v=>{const a=Math.abs(v);if(a>=1e12)return (v/1e12).toFixed(2)+"T";if(a>=1e9)return (v/1e9).toFixed(2)+"B";if(a>=1e6)return (v/1e6).toFixed(2)+"M";if(a>=1e3)return (v/1e3).toFixed(1)+"K";return v.toFixed(0)};
const fmtP=(v,d=3)=>(100*v).toFixed(d)+"%";
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;");
// ---------- tooltip
const tip=$("tip");
document.addEventListener("mousemove",e=>{const t=e.target.closest("[data-tip]");if(t){tip.innerHTML=t.getAttribute("data-tip");tip.style.opacity=1;
 const x=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8);tip.style.left=x+"px";tip.style.top=(e.clientY+14)+"px";}else tip.style.opacity=0;});
// ---------- filtering + aggregation over the Spark fact table
function rows(ignoreType){
 return DATA.fact.filter(r=>{const d=Math.floor((r[0]-1)/24)+1,h=(r[0]-1)%24;
  return d>=S.dFrom&&d<=S.dTo&&h>=S.hFrom&&h<=S.hTo&&(ignoreType||S.types.has(TYPES[r[1]]))&&(S.status==="all"||r[2]==+S.status);});
}
function agg(rs,keyFn){const m=new Map();for(const r of rs){const k=keyFn(r);let a=m.get(k);if(!a){a={n:0,f:0,amt:0,famt:0,ob:0,nb:0,od:0,nd:0,em:0,er:0,dz:0,fl:0};m.set(k,a)}
 a.n+=r[5];a.amt+=r[6];a.ob+=r[7];a.nb+=r[8];a.od+=r[9];a.nd+=r[10];a.em+=r[11];a.er+=r[12];a.dz+=r[13];if(r[2]){a.f+=r[5];a.famt+=r[6]}if(r[3])a.fl+=r[5];}return m;}
const total=rs=>agg(rs,()=>0).get(0)||{n:0,f:0,amt:0,famt:0,ob:0,nb:0,od:0,nd:0,em:0,er:0,dz:0,fl:0};
// ---------- chart primitives (plain SVG)
function vbar(el,items,o={}){const W=o.w||460,H=o.h||230,m={l:o.ml||56,r:10,t:18,b:o.mb||34};const iw=W-m.l-m.r,ih=H-m.t-m.b;
 const max=Math.max(...items.map(d=>d.v),1e-12)*1.12;const bw=iw/items.length;let s=`<svg viewBox="0 0 ${W} ${H}">`;
 for(let i=0;i<=4;i++){const y=m.t+ih-ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="#eceef2"/><text class="ax" x="${m.l-6}" y="${y+4}" text-anchor="end">${(o.yf||fmtB)(max*i/4)}</text>`;}
 items.forEach((d,i)=>{const h=ih*d.v/max,x=m.l+i*bw+bw*.18,w=bw*.64,y=m.t+ih-h;
  s+=`<rect x="${x}" y="${y}" width="${w}" height="${Math.max(h,0)}" rx="3" fill="${d.c||LEGIT}" opacity="${d.dim?0.3:1}"/>`;
  if(o.lab!==false)s+=`<text class="lab" x="${x+w/2}" y="${y-4}" text-anchor="middle">${(o.lf||o.yf||fmtB)(d.v)}</text>`;
  s+=`<text class="ax" x="${x+w/2}" y="${H-m.b+15}" text-anchor="middle">${esc(d.k)}</text>`;
  s+=`<rect class="${d.click?'hit':''}" data-i="${i}" x="${m.l+i*bw}" y="${m.t}" width="${bw}" height="${ih+18}" fill="transparent" data-tip="${d.tip||''}"/>`;});
 el.innerHTML=s+"</svg>";if(o.onClick)el.querySelectorAll("rect[data-i]").forEach(r=>r.onclick=()=>o.onClick(items[+r.dataset.i]));}
function hbar(el,items,o={}){const W=o.w||460,rh=o.rh||30,m={l:o.ml||120,r:70,t:6,b:6},H=m.t+m.b+rh*items.length,iw=W-m.l-m.r;
 const max=o.max||Math.max(...items.map(d=>d.v),1e-12);let s=`<svg viewBox="0 0 ${W} ${H}">`;
 items.forEach((d,i)=>{const y=m.t+i*rh,w=iw*d.v/max;s+=`<text class="ax" x="${m.l-8}" y="${y+rh/2+4}" text-anchor="end">${esc(d.k)}</text>`+
  `<rect x="${m.l}" y="${y+rh*.2}" width="${Math.max(w,0)}" height="${rh*.6}" rx="3" fill="${d.c||LEGIT}"/>`+
  `<text class="lab" x="${m.l+w+5}" y="${y+rh/2+4}">${(o.f||fmtB)(d.v)}</text>`+
  `<rect x="0" y="${y}" width="${W}" height="${rh}" fill="transparent" data-tip="${d.tip||''}"/>`;});
 el.innerHTML=s+"</svg>";}
function line(el,series,o={}){const W=o.w||900,H=o.h||220,m={l:58,r:14,t:12,b:32},iw=W-m.l-m.r,ih=H-m.t-m.b;
 const xs=series[0].pts.map(p=>p[0]);const x0=Math.min(...xs),x1=Math.max(...xs);const max=Math.max(...series.flatMap(s=>s.pts.map(p=>p[1])),1e-12)*1.1;
 const X=x=>m.l+(x1===x0?iw/2:iw*(x-x0)/(x1-x0)),Y=y=>m.t+ih-ih*y/max;let s=`<svg viewBox="0 0 ${W} ${H}">`;
 for(let i=0;i<=4;i++){const y=m.t+ih-ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="#eceef2"/><text class="ax" x="${m.l-6}" y="${y+4}" text-anchor="end">${(o.yf||fmtB)(max*i/4)}</text>`;}
 const ticks=o.ticks||6;for(let i=0;i<=ticks;i++){const v=Math.round(x0+(x1-x0)*i/ticks);s+=`<text class="ax" x="${X(v)}" y="${H-m.b+16}" text-anchor="middle">${v}</text>`;}
 s+=`<text class="ax" x="${m.l+iw/2}" y="${H-2}" text-anchor="middle">${o.xl||""}</text>`;
 series.forEach(se=>{s+=`<path d="${se.pts.map((p,i)=>(i?"L":"M")+X(p[0]).toFixed(1)+","+Y(p[1]).toFixed(1)).join("")}" fill="none" stroke="${se.c}" stroke-width="${se.w||2}" opacity="${se.o||1}" stroke-linejoin="round"/>`;});
 const step=xs.length>1?iw/(xs.length-1):iw;xs.forEach((x,i)=>{const t=(o.tipx||(v=>v))(x)+"<br>"+series.filter(se=>!se.noTip).map(se=>`${se.n}: <b>${(o.tf||fmtN)(se.pts[i][1])}</b>`).join("<br>");
  s+=`<rect x="${X(x)-step/2}" y="${m.t}" width="${Math.max(step,1)}" height="${ih}" fill="transparent" data-tip="${t}"/>`;});
 el.innerHTML=s+"</svg>";}
const legend=items=>`<div class="legend">${items.map(([n,c])=>`<span><i style="background:${c}"></i>${n}</span>`).join("")}</div>`;
const kpi=(l,v,s,cls)=>`<div class="kpi ${cls||'neu'}"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s||""}</div></div>`;
function toggleType(t){if(S.types.size===1&&S.types.has(t))S.types=new Set(TYPES);else S.types=new Set([t]);render();}
// ---------- pages
function page0(){const rs=rows(),T=total(rs);
 $("k0").innerHTML=kpi("Total transactions",fmtN(T.n),"in selection")+kpi("Fraudulent transactions",fmtN(T.f),fmtB(T.famt)+" in value","fraud")+
  kpi("Legitimate transactions",fmtN(T.n-T.f),"","legit")+kpi("Total amount",fmtB(T.amt),"sum of all amounts")+
  kpi("Fraud rate",T.n?fmtP(T.f/T.n,4):"–","fraud / all transactions","fraud")+kpi("Average amount",T.n?fmtB(T.amt/T.n):"–","per transaction");
 const items=[["Transactions",T.n-T.f,T.f],["Value",T.amt-T.famt,T.famt]];let s=`<svg viewBox="0 0 460 150">`;
 items.forEach(([k,l,f],i)=>{const y=20+i*62,tot=l+f||1,wl=330*l/tot,wf=330*f/tot;
  s+=`<text class="ax" x="0" y="${y+20}">${k}</text><rect x="90" y="${y}" width="${wl}" height="28" fill="${LEGIT}" rx="3" data-tip="Legitimate: ${fmtB(l)} (${fmtP(l/tot,3)})"/>`+
  `<rect x="${90+wl+(f?2:0)}" y="${y}" width="${Math.max(wf,f?3:0)}" height="28" fill="${FRAUD}" rx="3" data-tip="Fraud: ${fmtB(f)} (${fmtP(f/tot,3)})"/>`+
  `<text class="lab" x="90" y="${y+44}">Legit ${fmtP(l/tot,2)} · Fraud ${fmtP(f/tot,3)}</text>`;});
 $("e1").innerHTML=legend([["Legitimate",LEGIT],["Fraud",FRAUD]])+s+"</svg>";
 const byT=agg(rows(true),r=>r[1]);
 const mk=(fn,c,lab)=>TYPES.map((t,i)=>{const a=byT.get(i)||{n:0,f:0,amt:0};return {k:t.replace("_"," "),v:fn(a),c,dim:!S.types.has(t),click:1,t,
  tip:`<b>${t}</b><br>Transactions: ${fmtN(a.n)}<br>Fraud: ${fmtN(a.f)}<br>Fraud rate: ${a.n?fmtP(a.f/a.n,3):"–"}<br><i>click to filter</i>`}});
 vbar($("e2"),mk(a=>a.n,LEGIT),{onClick:d=>toggleType(d.t)});vbar($("e3"),mk(a=>a.f,FRAUD),{onClick:d=>toggleType(d.t),yf:fmtN});
 const byD=agg(rs,r=>Math.floor((r[0]-1)/24)+1),days=[];for(let d=S.dFrom;d<=S.dTo;d++)days.push(d);
 line($("e4"),[{n:"Transactions",c:LEGIT,pts:days.map(d=>[d,(byD.get(d)||{n:0}).n])}],{xl:"Day",w:560,tipx:v=>"Day "+v});
 line($("e5"),[{n:"Fraud",c:FRAUD,pts:days.map(d=>[d,(byD.get(d)||{f:0}).f])}],{xl:"Day",w:560,yf:fmtN,tipx:v=>"Day "+v});}
function page1(){const rs=rows(),T=total(rs),byT=agg(rs,r=>r[1]);
 $("k1").innerHTML=kpi("Fraud transactions",fmtN(T.f),"","fraud")+kpi("Fraud amount",fmtB(T.famt),T.amt?fmtP(T.famt/T.amt,2)+" of all value":"","fraud")+
  kpi("Fraud rate",T.n?fmtP(T.f/T.n,4):"–","","fraud")+kpi("Average fraud amount",T.f?fmtB(T.famt/T.f):"–","legit average: "+(T.n-T.f?fmtB((T.amt-T.famt)/(T.n-T.f)):"–"))+
  kpi("Flagged by built-in rule",fmtN(T.fl),"isFlaggedFraud = 1");
 const fp=TYPES.map((t,i)=>({t,a:byT.get(i)||{n:0,f:0,famt:0}}));
 vbar($("f1"),fp.map(({t,a})=>({k:t.replace("_"," "),v:a.f,c:FRAUD,tip:`<b>${t}</b><br>Fraud: ${fmtN(a.f)}<br>Share of fraud: ${T.f?fmtP(a.f/T.f,1):"–"}`})),{yf:fmtN,lf:v=>fmtN(v)+(T.f&&v?" ("+(100*v/T.f).toFixed(1)+"%)":"")});
 vbar($("f2"),fp.map(({t,a})=>({k:t.replace("_"," "),v:a.famt,c:FRAUD,tip:`<b>${t}</b><br>Fraud amount: ${fmtB(a.famt)}`})));
 const byB=agg(rs,r=>r[4]);vbar($("f3"),BUCKETS.map((b,i)=>{const a=byB.get(i)||{n:0,f:0};return {k:b.slice(3),v:a.n?a.f/a.n:0,c:FRAUD,tip:`<b>${b.slice(3)}</b><br>Transactions: ${fmtN(a.n)}<br>Fraud: ${fmtN(a.f)}<br>Rate: ${a.n?fmtP(a.f/a.n,3):"–"}`}}),{yf:v=>(100*v).toFixed(2)+"%"});
 const byH=agg(rs,r=>(r[0]-1)%24),hrs=[];for(let h=S.hFrom;h<=S.hTo;h++)hrs.push(h);
 vbar($("f4"),hrs.map(h=>{const a=byH.get(h)||{n:0,f:0};return {k:h,v:a.n?a.f/a.n:0,c:FRAUD,tip:`<b>Hour ${h}</b><br>Transactions: ${fmtN(a.n)}<br>Fraud: ${fmtN(a.f)}<br>Rate: ${a.n?fmtP(a.f/a.n,3):"–"}`}}),{yf:v=>(100*v).toFixed(1)+"%",lab:false});
 const byS=agg(rs,r=>r[0]),steps=[];for(let s=(S.dFrom-1)*24+1;s<=Math.min(S.dTo*24,743);s++){const h=(s-1)%24;if(h>=S.hFrom&&h<=S.hTo)steps.push(s)}
 line($("f5"),[{n:"Fraud",c:FRAUD,w:1.4,pts:steps.map(s=>[s,(byS.get(s)||{f:0}).f])}],{xl:"Step (hour)",h:200,w:1100,yf:fmtN,tipx:v=>"Step "+v+" (day "+(Math.floor((v-1)/24)+1)+", hour "+((v-1)%24)+")",ticks:10});
 $("f6").innerHTML=`<table><tr><th>Pattern</th><th class="num">Matching transactions</th><th class="num">Of which fraud</th><th class="num">Fraud rate</th><th class="num">Share of all fraud caught</th></tr>`+
  DATA.patterns.map(p=>`<tr><td>${esc(p.pattern)}</td><td class="num">${fmtN(p.matching_txns)}</td><td class="num">${fmtN(p.matching_fraud)}</td><td class="num">${p.fraud_rate_pct.toFixed(2)}%</td><td class="num">${p.fraud_coverage_pct.toFixed(2)}%</td></tr>`).join("")+"</table>";}
function page2(){const rs=rows(),T=total(rs),byT=agg(rs,r=>r[1]);const nSteps=new Set(rs.map(r=>r[0])).size||1;
 $("k2").innerHTML=kpi("Transactions",fmtN(T.n))+kpi("Total amount",fmtB(T.amt))+kpi("Average amount",T.n?fmtB(T.amt/T.n):"–")+
  kpi("Transactions per hour",fmtN(T.n/nSteps),"average over active steps")+kpi("Origin account emptied",T.n?fmtP(T.em/T.n,1):"–","old balance > 0, new = 0");
 const byS=agg(rs,r=>r[0]),steps=[];for(let s=(S.dFrom-1)*24+1;s<=Math.min(S.dTo*24,743);s++){const h=(s-1)%24;if(h>=S.hFrom&&h<=S.hTo)steps.push(s)}
 line($("t1"),[{n:"Transactions",c:LEGIT,w:1.3,pts:steps.map(s=>[s,(byS.get(s)||{n:0}).n])}],{xl:"Step (hour)",w:760,h:230,tipx:v=>"Step "+v+" (day "+(Math.floor((v-1)/24)+1)+", hour "+((v-1)%24)+")",ticks:8});
 hbar($("t2"),TYPES.map((t,i)=>{const a=byT.get(i)||{n:0,amt:0};return {k:t,v:a.n?a.amt/a.n:0,tip:`<b>${t}</b><br>Average amount: ${a.n?fmtN(a.amt/a.n):"–"}`}}),{w:380,ml:80,rh:38});
 const byB=agg(rs,r=>r[4]);vbar($("t3"),BUCKETS.map((b,i)=>{const a=byB.get(i)||{n:0};return {k:b.slice(3),v:a.n,tip:`<b>${b.slice(3)}</b><br>Transactions: ${fmtN(a.n)} (${T.n?fmtP(a.n/T.n,1):"–"})`}}));
 const byF=agg(rs,r=>r[2]);const grp=[["Origin before","ob"],["Origin after","nb"],["Dest. before","od"],["Dest. after","nd"]];
 const W=460,H=230,m={l:56,r:10,t:18,b:34},iw=W-m.l-m.r,ih=H-m.t-m.b;const vals=[0,1].map(f=>{const a=byF.get(f);return grp.map(([,k])=>a&&a.n?a[k]/a.n:0)});
 const max=Math.max(...vals.flat(),1)*1.12;let s=`<svg viewBox="0 0 ${W} ${H}">`;for(let i=0;i<=4;i++){const y=m.t+ih-ih*i/4;s+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="#eceef2"/><text class="ax" x="${m.l-6}" y="${y+4}" text-anchor="end">${fmtB(max*i/4)}</text>`}
 const gw=iw/grp.length;grp.forEach(([lab],g)=>{[0,1].forEach(f=>{const v=vals[f][g],h=ih*v/max,x=m.l+g*gw+gw*.14+f*gw*.37,w=gw*.34;
  s+=`<rect x="${x}" y="${m.t+ih-h}" width="${w}" height="${h}" rx="3" fill="${f?FRAUD:LEGIT}" data-tip="<b>${lab}</b><br>${f?"Fraud":"Legitimate"}: ${fmtN(v)}"/>`});
  s+=`<text class="ax" x="${m.l+g*gw+gw/2}" y="${H-m.b+15}" text-anchor="middle">${lab}</text>`});
 $("t4").innerHTML=legend([["Legitimate",LEGIT],["Fraud",FRAUD]])+s+"</svg>";
 $("t5").innerHTML=`<table><tr><th>Type</th><th class="num">Transactions</th><th class="num">Share</th><th class="num">Total amount</th><th class="num">Avg amount</th><th class="num">Fraud</th><th class="num">Fraud rate</th><th class="num">Origin emptied</th><th class="num">Origin balance error</th><th class="num">Dest. unchanged</th></tr>`+
  TYPES.map((t,i)=>{const a=byT.get(i);if(!a)return "";return `<tr><td>${t}</td><td class="num">${fmtN(a.n)}</td><td class="num">${fmtP(a.n/T.n,1)}</td><td class="num">${fmtB(a.amt)}</td><td class="num">${fmtN(a.amt/a.n)}</td><td class="num">${fmtN(a.f)}</td><td class="num">${fmtP(a.f/a.n,3)}</td><td class="num">${fmtP(a.em/a.n,1)}</td><td class="num">${fmtP(a.er/a.n,1)}</td><td class="num">${fmtP(a.dz/a.n,1)}</td></tr>`}).join("")+"</table>";}
function page3(){
 document.querySelectorAll("#fsToggle button").forEach(b=>b.classList.toggle("on",b.dataset.v===S.fs));
 document.querySelectorAll("#thToggle button").forEach(b=>b.classList.toggle("on",b.dataset.v===S.th));
 const M=DATA.metrics.filter(r=>r.feature_set===S.fs&&r.threshold_type===S.th);const sel=M.find(r=>r.model===S.model)||M[0];
 const best=S.fs==="full"?DATA.best:DATA.best_nb;
 $("mlnote").innerHTML=S.fs==="full"?`<b>Reading these results.</b> With balance features, tree models are almost perfect. Rows where the amount equals the whole origin balance are 100% fraud in this simulated dataset (8,018 rows, 97.6% of all fraud). That is a property of the PaySim simulator, and the dataset authors warn that fraud balances are affected. Switch to <b>Without balance features</b> to see a far more conservative estimate.`
  :`<b>Without balance features</b> (amount, type, hour of day only), the best PR-AUC drops to about 0.34. This is the realistic lower bound if balances were unavailable or unreliable.`;
 $("k3").innerHTML=kpi("Selected model",sel.model,sel.model===best?"best on validation PR-AUC":"")+kpi("Precision",sel.precision.toFixed(4),"of flagged, share truly fraud")+
  kpi("Recall",sel.recall.toFixed(4),"share of fraud caught","fraud")+kpi("F1-score",sel.f1.toFixed(4))+kpi("PR-AUC",sel.pr_auc.toFixed(4),"ROC-AUC "+sel.roc_auc.toFixed(4))+
  kpi("Missed frauds (FN)",fmtN(sel.fn),"false alarms (FP): "+fmtN(sel.fp),"fraud");
 $("m1").innerHTML=`<table><tr><th>Model</th><th class="num">Threshold</th><th class="num">Accuracy</th><th class="num">Precision</th><th class="num">Recall</th><th class="num">F1</th><th class="num">ROC-AUC</th><th class="num">PR-AUC</th><th class="num">Train PR-AUC</th></tr>`+
  M.map(r=>`<tr class="click ${r.model===sel.model?'sel':''}" data-m="${r.model}"><td><i style="display:inline-block;width:9px;height:9px;border-radius:2px;background:${MC[r.model]};margin-right:6px"></i>${r.model}${r.model===best?'<span class="badge">best</span>':''}</td><td class="num">${r.threshold.toFixed(2)}</td><td class="num">${r.accuracy.toFixed(4)}</td><td class="num">${r.precision.toFixed(4)}</td><td class="num">${r.recall.toFixed(4)}</td><td class="num">${r.f1.toFixed(4)}</td><td class="num">${r.roc_auc.toFixed(4)}</td><td class="num">${r.pr_auc.toFixed(4)}</td><td class="num">${r.train_pr_auc==null?"–":r.train_pr_auc.toFixed(4)}</td></tr>`).join("")+
  `</table><div class="note" style="margin-top:6px">Accuracy is ≥ 0.99 for every model because 99.7% of rows are legitimate. Judge the models by recall, precision and PR-AUC.</div>`;
 $("m1").querySelectorAll("tr[data-m]").forEach(tr=>tr.onclick=()=>{S.model=tr.dataset.m;render()});
 $("m2s").textContent=`${sel.model}, test split, threshold ${sel.threshold.toFixed(2)}. Rows = actual label, columns = model prediction.`;
 const cells=[["Actual legitimate",sel.tn,sel.fp],["Actual fraud",sel.fn,sel.tp]];
 let s=`<svg viewBox="0 0 420 200"><text class="ax" x="210" y="14" text-anchor="middle">Predicted legitimate</text><text class="ax" x="345" y="14" text-anchor="middle">Predicted fraud</text>`;
 cells.forEach(([lab,a,b],i)=>{const y=24+i*84;s+=`<text class="ax" x="0" y="${y+46}">${lab}</text>`;
  [[a,i===0?"#cce3fd":"#fde0d2",i===0?"True negative":"False negative (missed fraud)"],[b,i===0?"#fde0d2":"#cce3fd",i===0?"False positive (false alarm)":"True positive (fraud caught)"]].forEach(([v,c,n],j)=>{const x=145+j*135;
   s+=`<rect x="${x}" y="${y}" width="130" height="78" rx="6" fill="${c}" data-tip="${n}: ${fmtN(v)}"/><text x="${x+65}" y="${y+40}" text-anchor="middle" font-size="18" font-weight="600" fill="#191919">${fmtN(v)}</text><text class="ax" x="${x+65}" y="${y+60}" text-anchor="middle">${n.split(" (")[0]}</text>`;});});
 $("m2").innerHTML=s+"</svg>";
 const met=[["precision","Precision"],["recall","Recall"],["f1","F1"],["pr_auc","PR-AUC"]];const W=520,H=230,m={l:40,r:8,t:10,b:30},iw=W-m.l-m.r,ih=H-m.t-m.b;
 let g=`<svg viewBox="0 0 ${W} ${H}">`;for(let i=0;i<=4;i++){const y=m.t+ih-ih*i/4;g+=`<line x1="${m.l}" x2="${W-m.r}" y1="${y}" y2="${y}" stroke="#eceef2"/><text class="ax" x="${m.l-6}" y="${y+4}" text-anchor="end">${(i/4).toFixed(2)}</text>`}
 const gw=iw/met.length;met.forEach(([k,lab],gi)=>{DATA.models.forEach((mn,mi)=>{const r=M.find(x=>x.model===mn);const v=r[k],h=ih*v,x=m.l+gi*gw+gw*.1+mi*gw*.2,w=gw*.18;
  g+=`<rect x="${x}" y="${m.t+ih-h}" width="${w}" height="${h}" rx="2" fill="${MC[mn]}" opacity="${mn===sel.model?1:0.55}" data-tip="<b>${mn}</b><br>${lab}: ${v.toFixed(4)}"/>`});
  g+=`<text class="ax" x="${m.l+gi*gw+gw/2}" y="${H-m.b+16}" text-anchor="middle">${lab}</text>`});
 $("m3").innerHTML=legend(DATA.models.map(n=>[n,MC[n]]))+g+"</svg>";
 const cv=DATA.curves.filter(c=>c.feature_set===S.fs);const PW=520,PH=260,pm={l:44,r:10,t:10,b:36},pw=PW-pm.l-pm.r,ph=PH-pm.t-pm.b;
 let p=`<svg viewBox="0 0 ${PW} ${PH}">`;for(let i=0;i<=4;i++){const y=pm.t+ph-ph*i/4,x=pm.l+pw*i/4;p+=`<line x1="${pm.l}" x2="${PW-pm.r}" y1="${y}" y2="${y}" stroke="#eceef2"/><text class="ax" x="${pm.l-6}" y="${y+4}" text-anchor="end">${(i/4).toFixed(2)}</text><text class="ax" x="${x}" y="${PH-pm.b+15}" text-anchor="middle">${(i/4).toFixed(2)}</text>`}
 p+=`<text class="ax" x="${pm.l+pw/2}" y="${PH-2}" text-anchor="middle">Recall</text><text class="ax" transform="translate(10 ${pm.t+ph/2}) rotate(-90)" text-anchor="middle">Precision</text>`;
 DATA.models.forEach(mn=>{const pts=cv.filter(c=>c.model===mn).sort((a,b)=>a.threshold-b.threshold);const on=mn===sel.model;
  p+=`<path d="${pts.map((q,i)=>(i?"L":"M")+(pm.l+pw*q.recall).toFixed(1)+","+(pm.t+ph-ph*q.precision).toFixed(1)).join("")}" fill="none" stroke="${MC[mn]}" stroke-width="${on?3:1.6}" opacity="${on?1:0.6}"/>`;
  if(on)pts.forEach(q=>{p+=`<circle cx="${pm.l+pw*q.recall}" cy="${pm.t+ph-ph*q.precision}" r="5" fill="transparent" data-tip="<b>${mn}</b><br>threshold ${q.threshold.toFixed(2)}<br>precision ${q.precision.toFixed(4)}<br>recall ${q.recall.toFixed(4)}"/>`})});
 $("m4").innerHTML=legend(DATA.models.map(n=>[n,MC[n]]))+p+"</svg>";
 const fi=DATA.fi.filter(f=>f.model===sel.model&&f.feature_set===S.fs).sort((a,b)=>a.rank-b.rank);
 $("m5s").textContent=`${sel.model}: ${sel.model==="Logistic Regression"?"|standardised coefficient|":sel.model==="Gradient Boosting"?"impurity-based importance":"impurity-based importance"}, normalised to sum to 1`;
 hbar($("m5"),fi.map(f=>({k:f.feature,v:f.importance,tip:`<b>${f.feature}</b><br>importance ${f.importance.toFixed(4)} (rank ${f.rank})`})),{w:520,ml:160,rh:22,f:v=>v.toFixed(3)});
 const pb=DATA.pbt;$("m6s").textContent=`${pb[0].model} (best model, all features, tuned threshold), test split. Model predictions compared with the actual fraud labels.`;
 $("m6").innerHTML=`<table><tr><th>Type</th><th class="num">Actual fraud</th><th class="num">Predicted fraud</th><th class="num">Correctly predicted fraud</th><th class="num">Missed (FN)</th><th class="num">False alarms (FP)</th></tr>`+
  [...new Set(pb.map(r=>r.type))].map(t=>{const g=(a,p)=>pb.filter(r=>r.type===t&&r.actual===a&&r.predicted===p).reduce((s,r)=>s+r.count,0);
  return `<tr><td>${t}</td><td class="num">${fmtN(g(1,0)+g(1,1))}</td><td class="num">${fmtN(g(0,1)+g(1,1))}</td><td class="num">${fmtN(g(1,1))}</td><td class="num">${fmtN(g(1,0))}</td><td class="num">${fmtN(g(0,1))}</td></tr>`}).join("")+"</table>";}
// ---------- controls
function render(){document.querySelectorAll("nav button").forEach((b,i)=>b.classList.toggle("on",i===S.page));
 document.querySelectorAll(".page").forEach((p,i)=>p.classList.toggle("on",i===S.page));
 $("filters").style.display=S.page===3?"none":"flex";
 document.querySelectorAll(".chip").forEach(c=>c.classList.toggle("on",S.types.has(c.dataset.t)));
 $("dFrom").value=S.dFrom;$("dTo").value=S.dTo;$("hFrom").value=S.hFrom;$("hTo").value=S.hTo;$("status").value=S.status;
 [page0,page1,page2,page3][S.page]();}
$("nav").innerHTML=PAGES.map((p,i)=>`<button data-i="${i}">${i+1}. ${p}</button>`).join("");
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{S.page=+b.dataset.i;render();scrollTo(0,0)});
for(let d=1;d<=31;d++){$("dFrom").add(new Option(d,d));$("dTo").add(new Option(d,d))}
for(let h=0;h<24;h++){$("hFrom").add(new Option(h,h));$("hTo").add(new Option(h,h))}
$("typeChips").innerHTML=TYPES.map(t=>`<span class="chip" data-t="${t}">${t}</span>`).join("");
document.querySelectorAll(".chip").forEach(c=>c.onclick=()=>{const t=c.dataset.t;if(S.types.has(t)){if(S.types.size>1)S.types.delete(t)}else S.types.add(t);render()});
$("dFrom").onchange=e=>{S.dFrom=+e.target.value;if(S.dTo<S.dFrom)S.dTo=S.dFrom;render()};
$("dTo").onchange=e=>{S.dTo=+e.target.value;if(S.dFrom>S.dTo)S.dFrom=S.dTo;render()};
$("hFrom").onchange=e=>{S.hFrom=+e.target.value;if(S.hTo<S.hFrom)S.hTo=S.hFrom;render()};
$("hTo").onchange=e=>{S.hTo=+e.target.value;if(S.hFrom>S.hTo)S.hFrom=S.hTo;render()};
$("status").onchange=e=>{S.status=e.target.value;render()};
$("reset").onclick=()=>{Object.assign(S,{dFrom:1,dTo:31,hFrom:0,hTo:23,types:new Set(TYPES),status:"all"});render()};
document.querySelectorAll("#fsToggle button").forEach(b=>b.onclick=()=>{S.fs=b.dataset.v;S.model=S.fs==="full"?DATA.best:DATA.best_nb;render()});
document.querySelectorAll("#thToggle button").forEach(b=>b.onclick=()=>{S.th=b.dataset.v;render()});
const h=location.hash.match(/page=(\d)/);if(h)S.page=+h[1];
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()
