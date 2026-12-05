// Power Query (M) for every table. In Power BI Desktop:
// 1) Home > Transform data > New Parameter: name = DataFolder, type = Text,
//    value = full path of 04_Datasets_and_Artifacts\Dashboard_Data WITH a trailing backslash, e.g. G:\My Drive\Payment_Fraud_Investigation_Assistant\04_Datasets_and_Artifacts\Dashboard_Data\
// 2) Home > New Source > Blank Query > Advanced Editor, paste ONE block below,
//    then rename the query to the name in the comment above the block.
// Types are set with culture "en-US" so decimals parse correctly on any Windows locale.

// ===== Query name: fact_transactions_agg
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_transactions_agg.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"step", Int64.Type}, {"type", type text}, {"isFraud", Int64.Type}, {"isFlaggedFraud", Int64.Type}, {"amount_bucket", type text}, {"dest_type", type text}, {"txn_count", Int64.Type}, {"total_amount", type number}, {"sum_oldbalanceOrg", type number}, {"sum_newbalanceOrig", type number}, {"sum_oldbalanceDest", type number}, {"sum_newbalanceDest", type number}, {"orig_emptied_count", Int64.Type}, {"orig_error_count", Int64.Type}, {"dest_zero_both_count", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: dim_time
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_time.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"step", Int64.Type}, {"day", Int64.Type}, {"hour_of_day", Int64.Type}, {"week", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: dim_type
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_type.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"type", type text}, {"type_order", Int64.Type}, {"is_fraud_prone", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: dim_amount_bucket
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_amount_bucket.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"amount_bucket", type text}, {"bucket_order", Int64.Type}, {"lower_bound", type number}, {"upper_bound", type number}}, "en-US")
in
    Typed

// ===== Query name: dim_fraud_status
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_fraud_status.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"isFraud", Int64.Type}, {"fraud_status", type text}}, "en-US")
in
    Typed

// ===== Query name: fraud_transactions
let
    Source = Csv.Document(File.Contents(DataFolder & "fraud_transactions.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"fraud_id", Int64.Type}, {"step", Int64.Type}, {"day", Int64.Type}, {"hour_of_day", Int64.Type}, {"type", type text}, {"amount", type number}, {"amount_bucket", type text}, {"oldbalanceOrg", type number}, {"newbalanceOrig", type number}, {"oldbalanceDest", type number}, {"newbalanceDest", type number}, {"orig_balance_diff", type number}, {"dest_balance_diff", type number}, {"error_balance_orig", type number}, {"error_balance_dest", type number}, {"orig_emptied", Int64.Type}, {"dest_zero_both", Int64.Type}, {"isFlaggedFraud", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: suspicious_patterns
let
    Source = Csv.Document(File.Contents(DataFolder & "suspicious_patterns.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"pattern", type text}, {"matching_txns", Int64.Type}, {"matching_fraud", Int64.Type}, {"fraud_rate_pct", type number}, {"fraud_coverage_pct", type number}}, "en-US")
in
    Typed

// ===== Query name: balance_patterns
let
    Source = Csv.Document(File.Contents(DataFolder & "balance_patterns.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"type", type text}, {"isFraud", Int64.Type}, {"txn_count", Int64.Type}, {"avg_amount", type number}, {"avg_oldbalanceOrg", type number}, {"avg_orig_balance_diff", type number}, {"avg_dest_balance_diff", type number}, {"pct_orig_emptied", type number}, {"pct_dest_zero_both", type number}, {"pct_orig_error", type number}, {"pct_dest_error", type number}}, "en-US")
in
    Typed

// ===== Query name: model_metrics
let
    Source = Csv.Document(File.Contents(DataFolder & "model_metrics.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"model", type text}, {"feature_set", type text}, {"split", type text}, {"threshold_type", type text}, {"threshold", type number}, {"accuracy", type number}, {"precision", type number}, {"recall", type number}, {"f1", type number}, {"roc_auc", type number}, {"pr_auc", type number}, {"tp", Int64.Type}, {"fp", Int64.Type}, {"tn", Int64.Type}, {"fn", Int64.Type}, {"train_pr_auc", type number}, {"validation_pr_auc", type number}}, "en-US")
in
    Typed

// ===== Query name: confusion_matrix
let
    Source = Csv.Document(File.Contents(DataFolder & "confusion_matrix.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"model", type text}, {"feature_set", type text}, {"actual_label", type text}, {"predicted_label", type text}, {"count", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: feature_importance
let
    Source = Csv.Document(File.Contents(DataFolder & "feature_importance.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"model", type text}, {"feature_set", type text}, {"feature", type text}, {"importance", type number}, {"rank", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: model_curves
let
    Source = Csv.Document(File.Contents(DataFolder & "model_curves.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"model", type text}, {"feature_set", type text}, {"threshold", type number}, {"precision", type number}, {"recall", type number}, {"fpr", type number}, {"tpr", type number}}, "en-US")
in
    Typed

// ===== Query name: predictions_by_type
let
    Source = Csv.Document(File.Contents(DataFolder & "predictions_by_type.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"type", type text}, {"actual", Int64.Type}, {"predicted", Int64.Type}, {"count", Int64.Type}, {"model", type text}}, "en-US")
in
    Typed

// ===== Query name: ml_model_comparison
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_model_comparison.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"algorithm", type text}, {"version", type text}, {"selected", type logical}, {"val_PR_AUC", type number}, {"val_ROC_AUC", type number}, {"threshold(F1-opt)", type number}, {"val_precision", type number}, {"val_recall", type number}, {"val_F1", type number}, {"val_FPR", type number}, {"FN", Int64.Type}, {"FP", Int64.Type}, {"recall@0.5", type number}, {"precision@0.5", type number}, {"fit_s (1.94M rows)", type number}, {"score_ms_per_1k", type number}}, "en-US")
in
    Typed

// ===== Query name: ml_cross_validation
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_cross_validation.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"algorithm", type text}, {"version", type text}, {"cv_PR_AUC_mean", type number}, {"cv_PR_AUC_std", type number}, {"cv_ROC_AUC_mean", type number}, {"mean_fit_s_per_fold", type number}, {"total_s", type number}}, "en-US")
in
    Typed

// ===== Query name: ml_final_test_metrics
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_final_test_metrics.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"model", type text}, {"split", type text}, {"accuracy", type number}, {"precision", type number}, {"recall", type number}, {"f1", type number}, {"fpr", type number}, {"roc_auc", type number}, {"pr_auc", type number}, {"tp", Int64.Type}, {"fp", Int64.Type}, {"fn", Int64.Type}, {"tn", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: ml_confusion_matrix
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_confusion_matrix.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"actual_label", type text}, {"predicted_label", type text}, {"count", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: ml_risk_tiers
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_risk_tiers.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"tier", type text}, {"score_range", type text}, {"transactions", Int64.Type}, {"actual_fraud", Int64.Type}, {"false_alarms", Int64.Type}, {"precision_in_tier", type number}, {"share_of_all_fraud", type number}, {"cumulative_recall", type number}, {"investigations_needed_cumulative", Int64.Type}, {"tier_order", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: ml_shap_importance
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_shap_importance.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"feature", type text}, {"mean_abs_SHAP", type number}, {"rank", Int64.Type}}, "en-US")
in
    Typed

// ===== Query name: ml_test_predictions_agg
let
    Source = Csv.Document(File.Contents(DataFolder & "ml_test_predictions_agg.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"step", Int64.Type}, {"type", type text}, {"tier", type text}, {"outcome", type text}, {"transactions", Int64.Type}, {"amount", type number}, {"fraud", Int64.Type}}, "en-US")
in
    Typed
