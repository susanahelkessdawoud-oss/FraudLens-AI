"""Shared helpers for the PDF reports (HTML → PDF with headless Chromium via Playwright)."""
import base64
from pathlib import Path

import pandas as pd

CSS = """
@page{size:A4;margin:16mm}
body{font-family:"Segoe UI","DejaVu Sans",Arial,sans-serif;font-size:10.2pt;line-height:1.5;color:#1d1d1f}
h1{font-size:15pt;color:#0f2747;margin:18px 0 6px;border-bottom:2px solid #e3e8ef;padding-bottom:3px;page-break-after:avoid}
h2{font-size:12pt;color:#0f2747;margin:12px 0 4px;page-break-after:avoid}
p{margin:6px 0;text-align:justify}
code{font-family:"DejaVu Sans Mono",monospace;font-size:8.6pt;background:#f2f4f7;padding:0 3px;border-radius:3px}
table{border-collapse:collapse;width:100%;margin:8px 0 12px;font-size:8.4pt;page-break-inside:avoid}
caption{caption-side:top;text-align:left;font-weight:600;font-size:9pt;color:#444;margin-bottom:4px}
th{background:#0f2747;color:#fff;text-align:left;padding:4px 5px;font-weight:600}
td{border-bottom:1px solid #e6e9ee;padding:3px 5px;vertical-align:top}td.n{text-align:right;font-variant-numeric:tabular-nums}
tr:nth-child(even) td{background:#fafbfc}
figure{margin:8px 0 12px;text-align:center;page-break-inside:avoid}
figcaption{font-size:8.6pt;color:#555;margin-top:3px;text-align:left}
.cover{height:250mm;display:flex;flex-direction:column;justify-content:center;page-break-after:always}
.cover .kicker{color:#f47230;font-weight:700;letter-spacing:1px;text-transform:uppercase;font-size:10pt}
.cover h1{font-size:26pt;border:0;margin:8px 0 0;line-height:1.15}
.cover h2{font-size:14pt;color:#4a5568;font-weight:500;margin:8px 0 18px}
.meta{width:auto;margin-top:18px;font-size:10.5pt}.meta td{padding:4px 16px 4px 0;border:0;background:none!important}
.callout{background:#fff6ef;border:1px solid #f7c6a8;border-radius:8px;padding:9px 13px;font-size:9.4pt;margin:8px 0}
.ok{background:#eefaf4;border:1px solid #a7e3c7;border-radius:8px;padding:9px 13px;font-size:9.4pt;margin:8px 0}
ul,ol{margin:5px 0 5px 20px;padding:0}li{margin:2px 0}
"""


def img(path, caption, width="96%"):
    path = Path(path)
    if not path.exists():
        return f"<p><i>[figure missing: {path.name}]</i></p>"
    b = base64.b64encode(path.read_bytes()).decode()
    return f'<figure><img src="data:image/png;base64,{b}" style="width:{width}"><figcaption>{caption}</figcaption></figure>'


def table(df: pd.DataFrame, caption=None, fmt=None, max_rows=40):
    fmt = fmt or {}
    df = df.head(max_rows)
    head = "".join(f"<th>{c}</th>" for c in df.columns)
    body = ""
    for _, r in df.iterrows():
        cells = ""
        for c in df.columns:
            v = r[c]
            if c in fmt:
                txt = fmt[c](v)
            elif isinstance(v, float):
                txt = "–" if pd.isna(v) else (f"{v:,.4f}" if abs(v) < 1000 else f"{v:,.1f}")
            elif isinstance(v, (int,)) or "int" in str(type(v)):
                txt = f"{int(v):,}"
            else:
                txt = str(v)
            cells += f'<td class="{"n" if isinstance(v, (int, float)) or "int" in str(type(v)) or "float" in str(type(v)) else ""}">{txt}</td>'
        body += f"<tr>{cells}</tr>"
    cap = f"<caption>{caption}</caption>" if caption else ""
    return f"<table>{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def cover(kicker, title, subtitle, lead, note_html=""):
    return f"""<section class="cover"><div class="kicker">{kicker}</div><h1>{title}</h1><h2>{subtitle}</h2>
<p style="font-size:11.5pt;max-width:150mm">{lead}</p>
<table class="meta"><tr><td>Course</td><td>[Course name and code]</td></tr>
<tr><td>Team</td><td>Thomas Fekry (692400168)<br>Judy Melouk (692400103)<br>Susanah Elkess Dawoud (692400590)</td></tr>
<tr><td>Supervisor</td><td>[Instructor name]</td></tr><tr><td>Submission date</td><td>[Date]</td></tr></table>
{note_html}</section>"""


def render_pdf(html_body: str, out_pdf: Path, title: str):
    html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title><style>{CSS}</style></head><body>{html_body}</body></html>"
    out_pdf = Path(out_pdf)
    tmp = out_pdf.with_suffix(".html")
    tmp.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg = b.new_page(); pg.goto(tmp.as_uri())
        pg.pdf(path=str(out_pdf), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template=f"<div style='font-size:8px;color:#888;width:100%;text-align:center'>{title} · page "
                               "<span class='pageNumber'></span> of <span class='totalPages'></span></div>",
               margin={"top": "14mm", "bottom": "14mm", "left": "14mm", "right": "14mm"})
        b.close()
    tmp.unlink()
    print("wrote", out_pdf)
