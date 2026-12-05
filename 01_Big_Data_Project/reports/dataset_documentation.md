# Dataset documentation

## 1. Source and attribution

| Item | Value |
|---|---|
| Name | Synthetic Financial Datasets For Fraud Detection (PaySim) |
| Distributed via | Kaggle: <https://www.kaggle.com/datasets/ealaxi/paysim1> |
| Creator | Edgar Alonso Lopez-Rojas (with Ahmad Elmir and Stefan Axelsson) |
| Original publication | E. A. Lopez-Rojas, A. Elmir and S. Axelsson, "PaySim: A financial mobile money simulator for fraud detection," *28th European Modeling and Simulation Symposium (EMSS 2016)*, Larnaca, Cyprus, 2016. Proceedings page: <https://msc-les.org/proceedings/emss/emss2016/emss2016_249.html> |
| File used | `PS_20174392719_1491204439457_log.csv` (from the uploaded `archive (3).zip`) |
| Nature | **Synthetic.** PaySim is an agent-based simulator. It is calibrated on aggregated data from one month of real logs of a mobile-money service in an African country, and it injects fraudulent behaviour. |

The Kaggle description states that the file is scaled down to about 1/4 of the original simulation. It also warns that fraudulent transactions are cancelled in the simulation, so the balance columns of fraud rows should be treated with care. This project measures the effect of that warning directly (see `results.md`, ablation).

## 2. Profile (computed from the actual file)

Computed by `src/reference_profile.py` → `reports/profile.json`, and in Spark by `src/spark_processing.py` → `reports/spark_quality_report.json`.

| Property | Value |
|---|---|
| File size | 493,534,783 bytes (493.5 MB) |
| Records | **6,362,620** (> 500,000 ✔) |
| Columns | 11 |
| Missing values | **0** in every column |
| Exact duplicate rows | **0** |
| Fraud (`isFraud = 1`) | **8,213 (0.1291 %)** |
| Legitimate | 6,354,407 (99.8709 %) |
| `isFlaggedFraud = 1` | 16 (all 16 are actual fraud) |
| Time span | step 1–743 (hours) ≈ 31 days |
| Distinct origin accounts | 6,353,307 (almost one per transaction) |
| Distinct destination accounts | 2,722,362 |
| Zero-amount transactions | 16 |

### Transaction types

| type | transactions | share | fraud | fraud rate within type |
|---|---|---|---|---|
| CASH_OUT | 2,237,500 | 35.17 % | 4,116 | 0.1840 % |
| PAYMENT | 2,151,495 | 33.81 % | 0 | 0 |
| CASH_IN | 1,399,284 | 21.99 % | 0 | 0 |
| TRANSFER | 532,909 | 8.38 % | 4,097 | 0.7688 % |
| DEBIT | 41,432 | 0.65 % | 0 | 0 |

### Numerical summary

| column | mean | std | min | 25 % | median | 75 % | max |
|---|---|---|---|---|---|---|---|
| amount | 179,861.90 | 603,858.23 | 0 | 13,389.57 | 74,871.94 | 208,721.48 | 92,445,516.64 |
| oldbalanceOrg | 833,883.10 | 2,888,242.67 | 0 | 0 | 14,208.00 | 107,315.18 | 59,585,040.37 |
| oldbalanceDest | 1,100,701.67 | 3,399,180.11 | 0 | 0 | 132,705.67 | 943,036.71 | 356,015,889.35 |

## 3. Data dictionary

| # | Column | Spark type | Description |
|---|---|---|---|
| 1 | `step` | int | Simulated time unit; 1 step = 1 hour (1–743) |
| 2 | `type` | string | CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER |
| 3 | `amount` | double | Transaction amount in local currency |
| 4 | `nameOrig` | string | Origin account ID (prefix C = customer). Identifier; **not a model feature** |
| 5 | `oldbalanceOrg` | double | Origin balance before the transaction |
| 6 | `newbalanceOrig` | double | Origin balance after the transaction |
| 7 | `nameDest` | string | Destination account ID (C = customer, M = merchant). Identifier; not a feature |
| 8 | `oldbalanceDest` | double | Destination balance before (merchants: always 0, unknown) |
| 9 | `newbalanceDest` | double | Destination balance after |
| 10 | `isFraud` | int | **Target**: 1 = fraudulent transaction made by a simulated fraud agent |
| 11 | `isFlaggedFraud` | int | Simulator's built-in rule: TRANSFER > 200,000. **Excluded from models** (rule output, leakage risk) |

Derived columns are defined in `03_Integrated_System/Power_BI/data_model.md` and `src/data_preprocessing.py`.

## 4. Initial data-quality report

| Check | Result | Action |
|---|---|---|
| Missing values | 0 in all 11 columns | Rules still implemented and logged (drop rows missing a key column; impute missing balances with 0 and flag them) |
| Duplicates | 0 exact duplicates | `dropDuplicates()` kept; logged count = 0 |
| Invalid type / negative amount | 0 | filter kept; logged |
| Zero amounts | 16 rows (all fraud) | kept: valid records |
| Balance inconsistencies | `error_balance_orig ≠ 0` in 5,081,184 rows (79.9 %) | Not "fixed": documented PaySim behaviour, turned into a feature |
| Merchant balances | Destination balances of all PAYMENT rows (M accounts) are 0 | Kept; `dest_type` column added |
| Rows discarded | **0** | Processed row count = 6,362,620 |

## 5. Why this is a Big Data problem

* **Volume:** 6.36M rows and about 0.5 GB raw. The full PaySim run produced around 24M rows per simulation, and a production mobile-money operator generates this volume every few days. A single-threaded tool must hold everything in memory, while Spark partitions the work across cores or cluster nodes.
* **Velocity:** transactions arrive hourly (743 steps). The same Spark code can be moved to Structured Streaming.
* **Variety/veracity:** categorical, numerical and identifier fields; inconsistent balances; extreme class imbalance (1 fraud in 775 transactions).
* **Value:** the fraud is worth 12.06 billion in total (1.05 % of all value), even though fraud is only 0.13 % of transactions.
