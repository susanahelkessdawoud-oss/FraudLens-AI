"""Screenshots of every dashboard page + a scripted interaction check (needs playwright)."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / "05_Documentation_and_Demo" / "Screenshots"
OUT.mkdir(parents=True, exist_ok=True)
url = (ROOT / "dashboard" / "fraud_dashboard.html").as_uri()
names = ["page1_executive_overview", "page2_fraud_analysis", "page3_transaction_analysis", "page4_ml_performance"]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if len(sys.argv) < 2 else p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.goto(url)
    for i, n in enumerate(names):
        pg.click(f"nav button[data-i='{i}']")
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(OUT / f"html_{n}.png"), full_page=True)
    # interaction checks
    pg.click("nav button[data-i='0']")
    total = pg.inner_text("#k0 .kpi:nth-child(1) .v")
    pg.click(".chip[data-t='TRANSFER']"); pg.click(".chip[data-t='CASH_IN']"); pg.click(".chip[data-t='DEBIT']")
    pg.click(".chip[data-t='PAYMENT']")
    only_cash_out = pg.inner_text("#k0 .kpi:nth-child(1) .v"); fraud_co = pg.inner_text("#k0 .kpi:nth-child(2) .v")
    pg.click("#reset"); pg.select_option("#status", "1")
    fraud_only = pg.inner_text("#k0 .kpi:nth-child(1) .v")
    pg.click("#reset"); pg.select_option("#dFrom", "1"); pg.select_option("#dTo", "1")
    day1 = pg.inner_text("#k0 .kpi:nth-child(1) .v")
    pg.click("#reset")
    pg.screenshot(path=str(OUT / "html_filters_reset.png"))
    pg.click("nav button[data-i='3']"); pg.click("#fsToggle button[data-v='no_balance']")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / "html_page4_ml_no_balance.png"), full_page=True)
    print({"total": total, "cash_out_only": only_cash_out, "cash_out_fraud": fraud_co, "status_fraud": fraud_only,
           "day1": day1, "js_errors": errors})
    b.close()
