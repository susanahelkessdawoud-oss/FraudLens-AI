# EDA findings

All aggregates are computed over the full 6,362,620 rows (Spark SQL queries q01–q12 / `spark_sql_analysis.py`). Figures are in `reports/figures/`.

| Fig. | What it shows | Pattern discovered | Why it matters / conclusion |
|---|---|---|---|
| 01 Transaction types | Count of each type | CASH_OUT (35.2 %) and PAYMENT (33.8 %) dominate; TRANSFER is only 8.4 % | The data is dominated by low-risk activity, so a naive model sees mostly irrelevant rows |
| 02 Fraud by type | Fraud count and fraud rate per type | **All 8,213 frauds are TRANSFER (4,097) or CASH_OUT (4,116).** TRANSFER has the highest rate (0.77 %) | Matches PaySim's fraud scenario (take over account → transfer → cash out). Justifies restricting the model to these two types (2,770,409 rows) |
| 03 Amount distribution | Share of each class per log-amount bin | Fraud is shifted towards large amounts: median 441K vs 171K for legitimate TRANSFER/CASH_OUT; mean 1.47M vs 0.31M | Amount is informative but overlaps heavily, so it is not sufficient alone |
| 04 Time trends | Transactions and frauds per step | Legitimate volume follows a daily cycle, and 91 % of it happens in steps 1–400. Fraud stays flat at about 11 per hour (0–40) for all 743 steps | Fraud in the simulator is time-independent. A time-based split would change the class ratio drastically |
| 05 Hour of day | Volume and fraud rate per hour | Hours 2–4: 1–2 K transactions but about 300 frauds each, so the fraud rate is **16–22 %**. Daytime rate is about 0.07 % | Night-time transactions are far riskier, so `hour_of_day` is kept as a feature |
| 06 Balance behaviour | % of rows with each balance pattern | Fraud empties the origin account in 96–99 % of cases (legit about 42 %). For fraudulent TRANSFERs the destination balance stays at 0 in 99 % of cases. Legitimate rows have an origin balance error in 89–96 % of cases, fraud in only 1 % | The strongest signals are balance-based. This is consistent with the Kaggle warning that balances of fraud rows are affected by the simulator |
| 07 Amount vs balance | Scatter (log–log) | Fraud lies on the **amount = origin balance** diagonal | Leads to pattern P1: whole balance moved |
| 08 Correlation | Pearson matrix (TRANSFER + CASH_OUT) | `orig_balance_diff` (0.48) and `oldbalanceOrg` (0.35) correlate most with `isFraud`. `amount` correlates weakly (0.07). Old/new balance pairs are almost collinear (> 0.99 for destination) | Linear correlation understates the non-linear rules that trees find. Collinearity favours tree models over logistic regression |
| 09 Suspicious patterns | Fraud rate and coverage of 7 SQL rules | **P1 amount = oldbalanceOrg > 0: 8,018 rows, 100 % fraud, 97.6 % of all fraud.** The built-in rule (`isFlaggedFraud`) finds only 16 of 8,213 frauds (0.19 %). Amount at the 10M cap: 9 % fraud | One SQL rule almost solves the problem, which is a simulator artifact. Real data would not be this clean, so the ablation in the ML phase is essential |
| 10 Amount buckets | Fraud rate per amount bucket | Rate rises from 0.02–0.06 % below 100K to 1.9 % (1M–10M) and 5.1 % (≥ 10M) | Large transfers deserve review; buckets are useful as a Power BI slicer |

**Join findings.** In q11 (destination accounts joined back to transactions), 8,125 destination accounts received exactly one fraud and 44 received two. Mule-account concentration is therefore negligible in PaySim, so a destination-based feature would add little. In q12 (each transaction against its type average, broadcast join), CASH_OUT rows above 10× the type average are 96 % fraud (915 of 955).

**Anomalies noted:** 16 zero-amount transactions (all fraud). Merchant destination balances are always 0. About 80 % of rows have balances that do not reconcile with the amount. All of these are simulator conventions and were kept, not removed.
