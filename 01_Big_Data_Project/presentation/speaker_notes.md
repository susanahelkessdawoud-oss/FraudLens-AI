# Speaker notes

One short script per slide (also stored as notes inside the .pptx). About 1–1.5 minutes per slide, so roughly 18–20 minutes in total.

## Slide 1: Title

Welcome. Our project processes 6.36 million mobile-money transactions with Apache Spark, studies how fraud happens, trains machine-learning models to detect it, and presents everything in a Power BI dashboard. I will go through the problem, the data, the Spark pipeline, the analysis, the models and the dashboard.

## Slide 2: Problem statement

The key difficulty is imbalance. Only 0.13 percent of transactions are fraud, yet they carry 12 billion in value. A model that never predicts fraud would be 99.87 percent accurate, so we evaluate with precision, recall and PR-AUC instead.

## Slide 3: Project objectives

We had six objectives, from ingestion to the dashboard. The first three are the big-data engineering part, the last three the analytics and communication part.

## Slide 4: Dataset overview

PaySim is a simulator calibrated on one month of real mobile-money logs from an African operator; the Kaggle copy has 6.36 million rows. Data quality is clean: no missing values and no duplicates, and we verified this in Spark rather than assuming it. Notice that only TRANSFER and CASH_OUT contain fraud.

## Slide 5: Why Big Data?

The four Vs. Volume is the obvious one, but veracity matters too: most balances do not reconcile, and we had to decide whether that is an error or a signal. We treated it as a signal.

## Slide 6: System architecture

Data flows left to right: raw CSV, Spark ingestion with an explicit schema, cleaning and derived columns, Parquet storage partitioned by type. From Parquet we run Spark SQL and EDA aggregates, and the MLlib models. Both write small analytical tables that Power BI loads. A verification layer of automated tests checks every stage.

## Slide 7: PySpark implementation

Spark builds a plan and only runs it when an action like write or count is called: lazy evaluation. We partition the Parquet output by transaction type, so queries on TRANSFER and CASH_OUT skip the other folders. We cache the DataFrame because about twenty queries reuse it. The same code runs on a cluster by changing only the master URL.

## Slide 8: Data preprocessing

We never assumed the data were clean: Spark counted missing values, duplicates and invalid rows, and every count was zero, so no row was lost. Cleaning rules are still in the code and logged, so the pipeline is safe for new data.

## Slide 9: EDA: where and when

Fraud lives only in TRANSFER and CASH_OUT, which matches the fraud scenario: take over an account, transfer the money out, then cash out. Fraud happens at a constant rate day and night, but legitimate customers sleep, so at 3 am about one in five transactions is fraud.

## Slide 10: EDA: how fraud happens

The scatter plot shows fraud sitting on the diagonal where the amount equals the entire balance: fraudsters drain the account. As a Spark SQL rule this is 100 percent precise and catches 97.6 percent of fraud. That is suspiciously clean. The dataset authors warn that balances of fraud rows are affected by the simulator, so we treat it as a possible artifact.

## Slide 11: Machine-learning setup

We model only the two fraud-prone types. The split is based on the last digit of the account number, which is reproducible and keeps accounts separate. Instead of throwing away legitimate rows we weight fraud about 170 times more. Thresholds and the final model are chosen on the validation set; the test set is touched once. Finally, the ablation retrains everything without balance information.

## Slide 12: Chart: PR-AUC on the test split

With all features, the tree models are near perfect. The Random Forest, chosen on validation PR-AUC, catches 1,623 of 1,629 test frauds with zero false alarms. Logistic regression is much weaker because the rules are non-linear. Accuracy is above 0.99 for every model, so it tells us nothing. The orange bars are the honest part: without balance features PR-AUC falls to about 0.34. The near-perfect result is real for this dataset but relies on a simulator artifact.

## Slide 13: Power BI dashboard (demo)

Spark exports a star schema: one compact fact table and dimensions for time, type, amount bucket and fraud status, plus the model results. All DAX measures sum additive columns, so totals are exact for any filter. The screenshot is the HTML implementation of the same four-page design, built from the same files; the Power BI file follows the guide in the powerbi folder. Demo: filter to CASH_OUT, then switch to the ML page.

## Slide 14: Key findings

Six findings to remember. The most useful for a bank: monitor TRANSFER and CASH_OUT, watch accounts being emptied, and treat night-time and large transactions as higher risk. The model beats the built-in rule by a huge margin, but we are honest that real data will be harder.

## Slide 15: Challenges

Each challenge had a concrete answer. The most interesting was the too-good result: instead of celebrating 99.8 percent F1 we asked why, found the balance artifact, and quantified it with the ablation.

## Slide 16: Conclusion and future work

To conclude: we built a complete, reproducible big-data pipeline and verified every number end to end. Future work: run on a real cluster, stream the hourly batches, choose thresholds by monetary cost, and validate on data the model has never seen. Thank you, we are happy to take questions.
